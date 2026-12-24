import sys

wasm = sys.platform == "emscripten"


class RuntimeState:
    def __init__(self) -> None:
        self.elapsed_time = 0.0
        self.going_down_for_quit = False
        self.number_of_players = 1
        self.captured = 0
        self.returned = 0


runtime = RuntimeState()
