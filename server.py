#!/usr/bin/env python3
from __future__ import annotations

# before dictionary switch 151
import signal
import socket
from types import FrameType
from typing import Any

from Net import Server
from protocol import (
    ANGLE,
    BULLET,
    BY,
    CLONE,
    CLONE_HOOK,
    CLONE_SCALE,
    CLONE_STATE,
    CURRENT,
    DAMAGE,
    EXPLOSIVE,
    FLAG,
    FLAG_CAPTURE,
    FLAG_DROP,
    FLAG_OWNER_NONE,
    FLAG_OWNER_RETURNABLE,
    FLAG_RETURN,
    FLAG_SET_START,
    FLAG_TAKE,
    FLAME,
    GUN,
    HEAL,
    HEALTH,
    HOOK,
    INIT,
    JOIN,
    KILLER_NAME,
    KILLER_SCALE,
    LASER,
    LEAVE,
    MAN,
    NAME,
    OWNER,
    POSITION,
    RESET_HEALTH,
    SCALE,
    SCORE,
    SERVER_HOST,
    SERVER_PORT,
    SYNC,
    TAKER,
    VELOCITY,
    WHERE,
)
from runtime import wasm

print("---MASTERMIND SERVER---")


_SYNC_POS_KEYS = (MAN, BULLET, HOOK, CLONE, CLONE_HOOK)
_SYNC_VEL_KEYS = (MAN, BULLET)
_SYNC_SCALAR_KEYS = (
    SCALE,
    CLONE_SCALE,
    ANGLE,
    EXPLOSIVE,
    CLONE_STATE,
    GUN,
    FLAME,
    LASER,
    HOOK,
    CLONE_HOOK,
)


def _new_player_state() -> dict[str, Any]:
    return {
        POSITION: {
            MAN: [0.0, 0.0],
            BULLET: [0.0, 0.0],
            HOOK: [0.0, 0.0],
            CLONE: [0.0, 0.0],
            CLONE_HOOK: [0.0, 0.0],
        },
        HEALTH: 1,
        SCALE: 0.0,
        VELOCITY: {MAN: [0.0, 0.0], BULLET: [0.0, 0.0]},
        ANGLE: 0,
        SCORE: 0,
        EXPLOSIVE: 0,
        FLAG: {CURRENT: [0, 0], OWNER: 0, INIT: [0, 0]},
        CLONE_STATE: 0,
        GUN: 0,
        FLAME: 0,
        LASER: 0,
        HOOK: 0,
        CLONE_HOOK: 0,
        CLONE_SCALE: 0,
    }  # name, position, health, scale, velocity, angle, score, explosive, flag


def _reset_flag(player_state: dict[str, Any]) -> None:
    flag = player_state[FLAG]
    flag[OWNER] = FLAG_OWNER_NONE
    flag[CURRENT][0] = flag[INIT][0]
    flag[CURRENT][1] = flag[INIT][1]


def _apply_sync(player_state: dict[str, Any], payload: dict[str, Any]) -> None:
    for key in _SYNC_POS_KEYS:
        player_state[POSITION][key][0] = payload[POSITION][key][0]
        player_state[POSITION][key][1] = payload[POSITION][key][1]
    for key in _SYNC_VEL_KEYS:
        player_state[VELOCITY][key][0] = payload[VELOCITY][key][0]
        player_state[VELOCITY][key][1] = payload[VELOCITY][key][1]
    for key in _SYNC_SCALAR_KEYS:
        player_state[key] = payload[key]


class ServerHandler(Server):
    def __init__(self) -> None:
        Server.__init__(self)
        self.chat: dict[str, dict[str, Any]] = {}
        self.socket_to_players: dict[socket.socket, set[str]] = {}

    def connect_func(self, sock: socket.socket, host: str, port: int) -> None:
        print(f"Server successfully connected to {host} on port {port}!")

    def client_connect_func(
        self, sock: socket.socket, host: str, port: int, address: tuple[str, int]
    ) -> None:
        print(
            f"A client, (ip: {address[0]}, code: {address[1]}) "
            f"connected on port {port}!"
        )

    def client_disconnect_func(
        self, sock: socket.socket, host: str, port: int, address: tuple[str, int]
    ) -> None:
        print(
            f"A client, (ip: {address[0]}, code: {address[1]}) "
            f"disconnected from port {port}!"
        )
        disconnected_players = self.socket_to_players.pop(sock, set())
        for player_name in disconnected_players:
            self.chat.pop(player_name, None)
            for state in self.chat.values():
                if state[FLAG][OWNER] == player_name:
                    # return any flag held by the disconnected player
                    _reset_flag(state)

    def _process_command(self, cmd: Any, payload: Any) -> None:
        if cmd == SYNC:
            print(self.chat)
            # fixme this should all be automatic, based on what data is sent
            player = self.chat.get(payload[NAME])
            if player is not None:
                _apply_sync(player, payload)
        elif cmd == DAMAGE:
            target = self.chat.get(payload[NAME])
            if target is not None and target[SCALE] and target[HEALTH] > 0:
                target[HEALTH] -= 0.2 * payload[KILLER_SCALE] / target[SCALE]
                if target[HEALTH] <= 0:
                    target[HEALTH] = 0
                    killer = self.chat.get(payload[KILLER_NAME])
                    if killer is not None and killer is not target:
                        killer[SCORE] += 1  # add 1 to the score of the shooter
        elif cmd == RESET_HEALTH:
            target = self.chat.get(payload[NAME])
            if target is not None:
                target[HEALTH] = 1
        elif cmd == HEAL:
            target = self.chat.get(payload[NAME])
            if target is not None and target[SCALE]:
                target[HEALTH] = min(target[HEALTH] + 0.2 / target[SCALE] * 30, 1)
        elif cmd == JOIN:
            player_name = payload[NAME]
            if player_name not in self.chat:
                self.chat[player_name] = _new_player_state()
                self.socket_to_players.setdefault(self.sending_socket, set()).add(
                    player_name
                )
            print(self.chat)
        elif cmd == LEAVE:
            player_name = payload[NAME]
            self.chat.pop(player_name, None)
            if self.sending_socket in self.socket_to_players:
                self.socket_to_players[self.sending_socket].discard(player_name)
            for state in self.chat.values():
                if state[FLAG][OWNER] == player_name:
                    _reset_flag(state)
        elif cmd == FLAG_TAKE:
            target = self.chat.get(payload[NAME])
            taker = self.chat.get(payload[TAKER])
            if (
                target is not None
                and taker is not None
                and target[FLAG][OWNER] in (FLAG_OWNER_NONE, FLAG_OWNER_RETURNABLE)
            ):
                target[FLAG][OWNER] = payload[TAKER]
                taker[SCORE] += 3  # 3 points for a flag half capture
        elif cmd == FLAG_DROP:
            target = self.chat.get(payload[NAME])
            if target is not None:
                flag = target[FLAG]
                flag[OWNER] = FLAG_OWNER_RETURNABLE
                flag[CURRENT][0] = payload[WHERE][0]
                flag[CURRENT][1] = payload[WHERE][1]
        elif cmd == FLAG_CAPTURE:
            scorer = self.chat.get(payload[BY])
            target = self.chat.get(payload[NAME])
            if (
                scorer is not None
                and target is not None
                and target[FLAG][OWNER] == payload[BY]
            ):
                scorer[SCORE] += 7  # 7 points for a flag full capture
                _reset_flag(target)
        elif cmd == FLAG_SET_START:
            target = self.chat.get(payload[NAME])
            if target is not None:
                flag = target[FLAG]
                flag[INIT][0] = payload[INIT][0]
                flag[INIT][1] = payload[INIT][1]
                _reset_flag(target)
        elif cmd == FLAG_RETURN:
            target = self.chat.get(payload[NAME])
            if target is not None:
                _reset_flag(target)

    def handle_data(self, data: list[Any]) -> None:
        try:
            cmd = data[1]
            payload = data[2] if len(data) > 2 else None
            self._process_command(cmd, payload)
        except (IndexError, KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
            print(f"Warning: ignored invalid server packet ({exc!r}): {data!r}")

        self.send_data(self.chat)


def _main() -> None:
    if wasm:
        raise RuntimeError("The multiplayer server cannot run in the browser.")

    server = ServerHandler()
    server.connect(SERVER_HOST, SERVER_PORT)

    def stop_server(signum: int, frame: FrameType | None) -> None:
        server.looping = False
        print("\nShutting down server...")

    previous_sigint = signal.signal(signal.SIGINT, stop_server)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        signal.signal(signal.SIGINT, previous_sigint)
        server.quit()


if __name__ == "__main__":
    _main()
