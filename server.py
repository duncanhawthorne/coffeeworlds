#!/usr/bin/env python3
from __future__ import annotations

# before dictionary switch 151
import signal
import socket
from types import FrameType
from typing import Any

from runtime import wasm
from Net import Server
from protocol import (
    DAMAGE,
    FLAG_CAPTURE,
    FLAG_DROP,
    FLAG_RETURN,
    FLAG_SET_START,
    FLAG_TAKE,
    HEAL,
    JOIN,
    LEAVE,
    RESET_HEALTH,
    SYNC,
    FLAG_OWNER_NONE,
    FLAG_OWNER_RETURNABLE,
    ANGLE,
    BULLET,
    BY,
    CLONE,
    CLONE_HOOK,
    CLONE_SCALE,
    CLONE_STATE,
    CURRENT,
    EXPLOSIVE,
    FLAG,
    FLAME,
    GUN,
    HEALTH,
    HOOK,
    INIT,
    KILLER_NAME,
    KILLER_SCALE,
    LASER,
    MAN,
    NAME,
    OWNER,
    POSITION,
    SCALE,
    SCORE,
    TAKER,
    VELOCITY,
    WHERE,
    SERVER_HOST,
    SERVER_PORT,
)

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
        self.chat = {}
        self.warning_lights_count = 0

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
        print("warning lights going on")
        self.warning_lights_count = 1
        # if len(self.chat) == 1 or len(self.chat)==0:#the zero case is a legitimate last person leaving
        #    self.chat=[]#blank it because it wont update by itself
        #    self.warning_lights_count = 0
        #    print "warning lights going off"
        self.potential_crashers = list(self.chat)

    def _check_crashers(self, data: list[Any]) -> None:
        # crash detection##still sucks if sveral disconnect at once
        if self.warning_lights_count != 0:
            print(self.warning_lights_count)
            self.warning_lights_count += 1
            try:  # as on first connect of new guy there is no name sent
                if data[2][NAME] in self.potential_crashers:
                    self.potential_crashers.remove(data[2][NAME])
            except Exception:
                pass

        if self.warning_lights_count > 30:
            for crasher in self.potential_crashers:
                self.chat.pop(crasher, None)
            for crasher in self.potential_crashers:
                for item in self.chat:
                    if self.chat[item][FLAG][OWNER] == crasher:
                        # need to return it as could have dropped to infinity
                        _reset_flag(self.chat[item])

            self.warning_lights_count = 0
            print("warning lights going off")
        # crash detection#################

    def _process_command(self, cmd: Any, payload: Any) -> None:
        if cmd == SYNC:
            print(self.chat)
            # fixme this should all be automatic, based on what data is sent
            player = self.chat.get(payload[NAME])
            if player is not None:
                _apply_sync(player, payload)
        elif cmd == DAMAGE:
            target = self.chat.get(payload[NAME])
            if target is not None and target[SCALE]:
                target[HEALTH] -= 0.2 * payload[KILLER_SCALE] / target[SCALE]
                if target[HEALTH] <= 0:
                    target[HEALTH] = 0
                    killer = self.chat.get(payload[KILLER_NAME])
                    if killer is not None:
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
            self.chat[payload[NAME]] = _new_player_state()
            print(self.chat)
        elif cmd == LEAVE:
            self.chat.pop(payload[NAME], None)
        elif cmd == FLAG_TAKE:
            target = self.chat.get(payload[NAME])
            taker = self.chat.get(payload[TAKER])
            if target is not None and taker is not None:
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
            if scorer is not None:
                scorer[SCORE] += 7  # 7 points for a flag full capture
            target = self.chat.get(payload[NAME])
            if target is not None:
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
            self._check_crashers(data)

            cmd = data[1]
            payload = data[2] if len(data) > 2 else None
            self._process_command(cmd, payload)
        except Exception as exc:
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
