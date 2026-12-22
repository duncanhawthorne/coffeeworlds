#!/usr/bin/env python3
from __future__ import annotations

print("---MASTERMIND SERVER---")
# before dictionary switch 151
import signal
from typing import Any

from game_state import wasm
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
    NO_MESSAGE,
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
        self.warninglightscount = 0

    def connect_func(self, sock: Any, host: str, port: int) -> None:
        print(f"Server successfully connected to {host} on port {port}!")

    def client_connect_func(
        self, sock: Any, host: str, port: int, address: tuple[str, int]
    ) -> None:
        print(
            f"A client, (ip: {address[0]}, code: {address[1]}) "
            f"connected on port {port}!"
        )

    def client_disconnect_func(
        self, sock: Any, host: str, port: int, address: tuple[str, int]
    ) -> None:
        print(
            f"A client, (ip: {address[0]}, code: {address[1]}) "
            f"disconnected from port {port}!"
        )
        print("warning lights going on")
        self.warninglightscount = 1
        # if len(self.chat) == 1 or len(self.chat)==0:#the zero case is a legitimate last person leaving
        #    self.chat=[]#blank it because it wont update by itself
        #    self.warninglightscount = 0
        #    print "warning lights going off"
        self.potentialcrashers = []
        for first in self.chat:
            # self.potentialcrashers.append(line["name"])
            self.potentialcrashers.append(first)

    def add_message(self, message: Any) -> None:
        self.chat.append(message)
        if len(self.chat) >= 60:
            self.chat = self.chat[1:]

    def _check_crashers(self, data: Any) -> None:
        # crash detection##still sucks if sveral disconnect at once
        if self.warninglightscount != 0:
            print(self.warninglightscount)
            self.warninglightscount += 1
            try:  # as on first connect of new guy there is no name sent
                if data[2][NAME] in self.potentialcrashers:
                    self.potentialcrashers.remove(data[2][NAME])
            except Exception:
                pass

        if self.warninglightscount > 30:
            for crasher in self.potentialcrashers:
                del self.chat[crasher]
            for crasher in self.potentialcrashers:
                for item in self.chat:
                    if self.chat[item][FLAG][OWNER] == crasher:
                        # need to return it as could have dropped to infinity
                        _reset_flag(self.chat[item])

            self.warninglightscount = 0
            print("warning lights going off")
        # crash detection#################

    def handle_data(self, data: Any) -> None:
        self._check_crashers(data)

        self.wantdataback = 0
        if data[1] == SYNC:
            self.wantdataback = 1
            print(self.chat)
            # fixme this should all be automatic, based on what data is sent
            _apply_sync(self.chat[data[2][NAME]], data[2])
        elif data[1] == DAMAGE:
            self.chat[data[2][NAME]][HEALTH] -= (
                0.2 * data[2][KILLER_SCALE] / (self.chat[data[2][NAME]][SCALE])
            )
            if self.chat[data[2][NAME]][HEALTH] <= 0:
                self.chat[data[2][NAME]][HEALTH] = 0
                self.chat[data[2][KILLER_NAME]][
                    SCORE
                ] += 1  # add 1 to the score of the shooter
        elif data[1] == RESET_HEALTH:
            self.chat[data[2][NAME]][HEALTH] = 1
        elif data[1] == HEAL:
            self.chat[data[2][NAME]][HEALTH] += (
                0.2 / (self.chat[data[2][NAME]][SCALE]) * 30
            )
            self.chat[data[2][NAME]][HEALTH] = min(
                self.chat[data[2][NAME]][HEALTH], 1
            )
        elif data[1] == JOIN:
            self.chat[data[2][NAME]] = _new_player_state()
            print(self.chat)
        elif data[1] == LEAVE:
            del self.chat[data[2][NAME]]
        elif data[1] == FLAG_TAKE:
            self.chat[data[2][NAME]][FLAG][OWNER] = data[2][TAKER]
            self.chat[data[2][TAKER]][
                SCORE
            ] += 3  # 3 points for a flag half capture
        elif data[1] == FLAG_DROP:
            self.chat[data[2][NAME]][FLAG][OWNER] = FLAG_OWNER_RETURNABLE
            self.chat[data[2][NAME]][FLAG][CURRENT][0] = data[2][WHERE][0]
            self.chat[data[2][NAME]][FLAG][CURRENT][1] = data[2][WHERE][1]
        elif data[1] == FLAG_CAPTURE:
            self.chat[data[2][BY]][SCORE] += 7  # 7 points for a flag full capture
            _reset_flag(self.chat[data[2][NAME]])
        elif data[1] == FLAG_SET_START:
            self.chat[data[2][NAME]][FLAG][INIT][0] = data[2][INIT][0]
            self.chat[data[2][NAME]][FLAG][INIT][1] = data[2][INIT][1]
            _reset_flag(self.chat[data[2][NAME]])
        elif data[1] == FLAG_RETURN:
            _reset_flag(self.chat[data[2][NAME]])
        elif data[1] == NO_MESSAGE:
            self.wantdataback = 1

        self.wantdataback = 1
        if self.wantdataback == 1:  # possible way to reduce bandwidth later
            # print "sending it back"
            self.send_data(self.chat)


def _main() -> None:
    if wasm:
        raise RuntimeError("The multiplayer server cannot run in the browser.")

    server = ServerHandler()
    server.connect(SERVER_HOST, SERVER_PORT)

    def stop_server(signum: int, frame: Any) -> None:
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
