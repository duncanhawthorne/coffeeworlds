from __future__ import annotations

import contextlib
import queue
import random
from typing import Any
import threading

from display import display
from runtime import runtime, wasm
from world import world
from protocol import (
    ACTION_UPDATE,
    DAMAGE,
    FLAG_CAPTURE,
    FLAG_DROP,
    FLAG_RETURN,
    FLAG_SET_START,
    FLAG_TAKE,
    HEAL,
    JOIN,
    LEAVE,
    NO_MESSAGE,
    RESET_HEALTH,
    SYNC,
    FLAG_OWNER_NONE,
    FLAG_OWNER_RETURNABLE,
    BY,
    INIT,
    KILLER_NAME,
    KILLER_SCALE,
    NAME,
    SCORE,
    TAKER,
    WHERE,
    SERVER_HOST,
    SERVER_PORT,
)

if not wasm:
    from Net import receive_data, send_data, socket


class _LocalState:
    def __init__(self) -> None:
        self.score_average = 0
        self.scores = [0]
        self.chat = []


_local_state = _LocalState()
_sock_lock = threading.Lock()
_pending_heals: queue.SimpleQueue[str] = queue.SimpleQueue()


def _connect() -> socket.socket:
    client_server_sock_tmp = socket.socket()
    client_server_sock_tmp.settimeout(5)
    try:
        client_server_sock_tmp.connect((SERVER_HOST, SERVER_PORT))
    except OSError:
        client_server_sock_tmp.close()
        raise
    return client_server_sock_tmp


def _send_update(command: int | None, payload: dict[str, Any] | None = None) -> Any:
    message: list[Any] = [ACTION_UPDATE, command]
    if payload is not None:
        message.append(payload)
    with _sock_lock:
        if client_server_sock is None:
            raise ConnectionError("Not connected to server")
        send_data(client_server_sock, message)
        return receive_data(client_server_sock)


def send_flag_return(owner_name: str | None) -> None:
    if client_server_sock is not None:
        try:
            _send_update(FLAG_RETURN, {NAME: owner_name})
        except Exception as error:
            print(f"Warning: could not send flag return: {error}")


def queue_heal(player_name: str | None) -> None:
    if is_server_connected() and player_name is not None:
        _pending_heals.put(player_name)


def _deal_with_data() -> None:
    runtime.number_of_players = len(_local_state.chat)
    _local_state.scores = [p[SCORE] for p in _local_state.chat.values()]
    _local_state.score_average = sum(_local_state.scores) / runtime.number_of_players

    for c, player_data in _local_state.chat.items():
        local_match = next(
            (item for item in world.man_and_bots if item.name == c), None
        )
        if local_match is not None:
            local_match.apply_server_state(
                player_data,
                _local_state.scores,
                on_flag_drop=lambda flag, m=local_match: _send_update(
                    FLAG_DROP,
                    {
                        NAME: flag.parent.name,
                        WHERE: [m.pos.x, m.pos.y],
                    },
                ),
                on_reset_health=lambda m=local_match: _send_update(
                    RESET_HEALTH, {NAME: m.name}
                ),
            )
            continue  # uncomment this will turn off seeing network image of bots#not redundant

        for opponent in world.potential_opponents:
            if opponent.name == c:
                opponent.apply_server_state(player_data, _local_state.scores)
                break  # as we have found one to update
            if opponent.name is None:  # need to create another opponent
                world.register_opponent(opponent, c)
                break  # as we have found one to set

    for ground in list(world.solids):  # to need to remove an opponent
        if (
            ground in world.potential_opponents
            and ground.name not in _local_state.chat
        ):  # this comes up with supposedly alive opponents (ie drawn opponents)
            world.unregister_opponent(ground)


def _transfer_data() -> None:
    for item in world.bots + [world.man]:  # sends all the data to the server
        _local_state.chat = _send_update(
            SYNC, item.to_sync_payload()
        )  # send your position / get data from server

    _deal_with_data()  # create a new ground setup basically

    for item in list(
        world.list_of_deaths
    ):  # process the deaths recorded by bullet/beam hits
        if item[0].name is not None:
            _send_update(
                DAMAGE,
                {
                    NAME: item[0].name,
                    KILLER_SCALE: item[1].scale,
                    KILLER_NAME: item[1].name,
                },
            )  # "-"#will be ignored by server for addding score
        world.list_of_deaths.remove(item)

    while not _pending_heals.empty():
        _send_update(HEAL, {NAME: _pending_heals.get_nowait()})
    for player in world.man_and_bots:  # ie man and all bots
        captured_flags, returned, taken_names = player.drain_flag_events()
        for flag in captured_flags:
            _send_update(FLAG_CAPTURE, {NAME: flag.parent.name, BY: player.name})
        if returned:
            _send_update(FLAG_RETURN, {NAME: player.name})
        for item in taken_names:
            _send_update(FLAG_TAKE, {NAME: item, TAKER: player.name})


def _mass_transfer() -> None:
    global client_server_sock, clean_up_complete
    # try:
    while 1:
        display.clock.tick(20)
        # display.clock.tick(60) #maybe there should be some sort of ticking, but just thought try as fast as possible
        # time.sleep(0.016)
        if runtime.going_down_for_quit:
            try:
                client_server_sock.settimeout(5)
                for homer in world.man_and_bots:
                    for flag in homer.iter_held_flags():
                        _send_update(
                            FLAG_DROP,
                            {
                                NAME: flag.parent.name,
                                WHERE: [homer.pos.x, homer.pos.y],
                            },
                        )  # fixme could go wrong if someone is freefalling when they legitimately quit

                # send_data(client_server_sock,[ACTION_UPDATE,"-",(man.name, "empty")]) #why is this necesary!, put it here instead of other thread
                # trash = receive_data(client_server_sock)

                for item in world.man_and_bots:
                    _send_update(LEAVE, {NAME: item.name})
            except Exception as error:
                print(f"Could not complete server cleanup: {error}")
            finally:
                try:
                    client_server_sock.close()
                finally:
                    clean_up_complete = 1
            return
        else:
            try:
                _transfer_data()
            except Exception as error:
                print(f"Lost connection to server: {error}")
                for ground in list(world.solids):
                    if ground in world.potential_opponents:
                        world.unregister_opponent(ground)
                if client_server_sock is not None:
                    with contextlib.suppress(OSError):
                        client_server_sock.close()
                    client_server_sock = None
                clean_up_complete = 1
                return


def _set_name() -> str:
    prompt = "What is your screen name?  "
    while True:
        nametmp = input(prompt)
        prompt = "Sorry, name already taken. Please enter a new one: "
        if not nametmp.strip(" "):
            continue
        if nametmp in _local_state.chat or nametmp in (
            FLAG_OWNER_NONE,
            FLAG_OWNER_RETURNABLE,
        ):
            continue
        return nametmp


def initial_and_ongoing_transfer() -> None:
    if wasm:
        return
    if client_server_sock is None:
        return

    for player in world.man_and_bots:
        # join the server
        _send_update(
            JOIN, {NAME: player.name}
        )  # empty data to turn it into a tuple, should be able to use a *
        _send_update(None)

    for player in world.man_and_bots:
        _send_update(
            FLAG_SET_START,
            {NAME: player.name, INIT: [player.spawn_pos.x, player.spawn_pos.y]},
        )

    runtime.while_count = 0  # need this!
    _transfer_data()  # one head start of data transfer, probably not necessary
    threading.Thread(target=_mass_transfer, daemon=True).start()


def is_server_connected() -> bool:
    return not wasm and client_server_sock is not None


def cleanup_still_in_progress() -> bool:
    if wasm:
        return False
    return clean_up_complete == 0


client_server_sock: Any = None
clean_up_complete = 1
name = "offline-wasm" if wasm else ""


def connect() -> None:
    """Connect to the game server (if available on desktop) and set the player's screen name."""
    global client_server_sock, clean_up_complete, name

    if wasm:
        client_server_sock = None
        clean_up_complete = 1
        name = "offline-wasm"
        return

    clean_up_complete = 0
    try:
        client_server_sock = _connect()
    except OSError:
        client_server_sock = None

    _local_state.chat = []

    if client_server_sock is None:
        print("server.py not running")
        name = "offline-" + "".join(
            random.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(12)
        )
        clean_up_complete = 1
    else:
        _local_state.chat = _send_update(
            NO_MESSAGE
        )  # empty unused message just to connect / get data from server
        name = _set_name()
