from __future__ import annotations

import asyncio
import contextlib
import queue
import random
import threading
from typing import Any

from protocol import (
    ACTION_UPDATE,
    BY,
    DAMAGE,
    FLAG_CAPTURE,
    FLAG_DROP,
    FLAG_OWNER_NONE,
    FLAG_OWNER_RETURNABLE,
    FLAG_RETURN,
    FLAG_SET_START,
    FLAG_TAKE,
    HEAL,
    INIT,
    JOIN,
    KILLER_NAME,
    KILLER_SCALE,
    LEAVE,
    NAME,
    NO_MESSAGE,
    RESET_HEALTH,
    SCORE,
    SERVER_HOST,
    SERVER_PORT,
    SYNC,
    TAKER,
    WHERE,
)
from runtime import runtime, wasm
from world import world

if not wasm:
    from Net import receive_data, send_data, socket
    from Net.Errors import JSONError, SocketError

    _NETWORK_ERRORS: tuple[type[Exception], ...] = (OSError, SocketError, JSONError)
else:
    _NETWORK_ERRORS = (OSError,)


class _LocalState:
    def __init__(self) -> None:
        self.score_average = 0
        self.scores = [0]
        self.chat = []


_local_state = _LocalState()
_sock_lock = threading.Lock()
_state_lock = threading.Lock()
_outgoing_events: queue.SimpleQueue[tuple[int, dict[str, Any]]] = queue.SimpleQueue()
_outgoing_syncs: list[dict[str, Any]] = []
_incoming_chat: dict[str, Any] | None = None
_disconnected = False
_shutdown_queued = False
_shutdown_event = threading.Event()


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
    if is_server_connected() and owner_name is not None:
        _outgoing_events.put((FLAG_RETURN, {NAME: owner_name}))


def queue_heal(player_name: str | None) -> None:
    if is_server_connected() and player_name is not None:
        _outgoing_events.put((HEAL, {NAME: player_name}))


def _deal_with_data(chat: dict[str, Any]) -> None:
    """Apply a server state snapshot on the main thread."""
    if not chat:
        return
    _local_state.chat = chat
    runtime.number_of_players = len(chat)
    _local_state.scores = [p[SCORE] for p in chat.values()]
    _local_state.score_average = sum(_local_state.scores) / runtime.number_of_players

    for c, player_data in chat.items():
        local_match = next(
            (item for item in world.man_and_bots if item.name == c), None
        )
        if local_match is not None:
            local_match.apply_server_state(
                player_data,
                _local_state.scores,
                on_flag_drop=lambda flag, m=local_match: _outgoing_events.put(
                    (
                        FLAG_DROP,
                        {
                            NAME: flag.parent.name,
                            WHERE: [m.pos.x, m.pos.y],
                        },
                    )
                ),
                on_reset_health=lambda m=local_match: _outgoing_events.put(
                    (RESET_HEALTH, {NAME: m.name})
                ),
            )
            continue  # uncomment this will turn off seeing network image of bots#not redundant

        opponent = next(
            (opp for opp in world.potential_opponents if opp.name == c), None
        )
        if opponent is None:
            opponent = world.register_opponent(c)
        opponent.apply_server_state(player_data, _local_state.scores)

    for opponent in list(world.potential_opponents):
        if opponent.name not in chat:
            world.unregister_opponent(opponent)


def _process_offline_deaths() -> None:
    for item in list(world.list_of_deaths):
        target, killer = item[0], item[1]
        if target in world.man_and_bots:
            target.take_damage(killer)
        world.list_of_deaths.remove(item)


def poll() -> None:
    """Apply latest network snapshot and collect outgoing events on the main thread."""
    global _incoming_chat, _disconnected, _shutdown_queued

    if wasm:
        _process_offline_deaths()
        return

    with _state_lock:
        disconnected = _disconnected
        _disconnected = False
        chat = _incoming_chat
        _incoming_chat = None

    if disconnected:
        for opponent in list(world.potential_opponents):
            world.unregister_opponent(opponent)
        return

    if client_server_sock is None:
        _process_offline_deaths()
        return

    if runtime.going_down_for_quit and not _shutdown_queued:
        _shutdown_queued = True
        for homer in world.man_and_bots:
            for flag in homer.iter_held_flags():
                _outgoing_events.put(
                    (
                        FLAG_DROP,
                        {
                            NAME: flag.parent.name,
                            WHERE: [homer.pos.x, homer.pos.y],
                        },
                    )
                )  # fixme could go wrong if someone is freefalling when they legitimately quit
        for item in world.man_and_bots:
            _outgoing_events.put((LEAVE, {NAME: item.name}))
        _shutdown_event.set()
        return

    if chat is not None:
        _deal_with_data(chat)

    for item in list(
        world.list_of_deaths
    ):  # process the deaths recorded by bullet/beam hits
        if item[0].name is not None:
            killer_scale = (
                item[1].scale * 0.1 if item[1] in world.bots else item[1].scale
            )
            _outgoing_events.put(
                (
                    DAMAGE,
                    {
                        NAME: item[0].name,
                        KILLER_SCALE: killer_scale,
                        KILLER_NAME: item[1].name,
                    },
                )
            )  # "-"#will be ignored by server for addding score
        world.list_of_deaths.remove(item)

    for player in world.man_and_bots:  # ie man and all bots
        captured_flags, returned, taken_names = player.drain_flag_events()
        for flag in captured_flags:
            _outgoing_events.put(
                (FLAG_CAPTURE, {NAME: flag.parent.name, BY: player.name})
            )
        if returned:
            _outgoing_events.put((FLAG_RETURN, {NAME: player.name}))
        for item in taken_names:
            _outgoing_events.put((FLAG_TAKE, {NAME: item, TAKER: player.name}))

    syncs = [item.to_sync_payload() for item in world.bots + [world.man]]
    with _state_lock:
        _outgoing_syncs[:] = syncs


def _transfer_data() -> None:
    """Send latest sync payloads and queued events over the socket (network thread only)."""
    global _incoming_chat

    with _state_lock:
        syncs = list(_outgoing_syncs)

    latest_chat: dict[str, Any] | None = None
    for payload in syncs:  # sends all the data to the server
        latest_chat = _send_update(
            SYNC, payload
        )  # send your position / get data from server

    if latest_chat is not None:
        with _state_lock:
            _incoming_chat = latest_chat

    while not _outgoing_events.empty():
        command, payload = _outgoing_events.get_nowait()
        _send_update(command, payload)


async def _mass_transfer() -> None:
    """Background network loop: performs only socket I/O, never mutates world/Pygame state."""
    global client_server_sock, clean_up_complete, _disconnected
    while True:
        await asyncio.sleep(1 / 20)
        if _shutdown_event.is_set():
            try:
                if client_server_sock is not None:
                    client_server_sock.settimeout(5)
                while not _outgoing_events.empty():
                    command, payload = _outgoing_events.get_nowait()
                    _send_update(command, payload)
            except _NETWORK_ERRORS as error:
                print(f"Could not complete server cleanup: {error}")
            finally:
                if client_server_sock is not None:
                    with contextlib.suppress(OSError):
                        client_server_sock.close()
                    client_server_sock = None
                clean_up_complete = 1
            return

        try:
            _transfer_data()
        except _NETWORK_ERRORS as error:
            print(f"Lost connection to server: {error}")
            if client_server_sock is not None:
                with contextlib.suppress(OSError):
                    client_server_sock.close()
                client_server_sock = None
            with _state_lock:
                _disconnected = True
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

    runtime.elapsed_time = 0.0  # need this!
    poll()  # capture initial sync payloads before starting background transfer
    _transfer_data()  # one head start of data transfer, probably not necessary
    poll()  # apply initial snapshot on the main thread
    threading.Thread(target=lambda: asyncio.run(_mass_transfer()), daemon=True).start()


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
