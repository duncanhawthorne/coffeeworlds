import sys
from pygame import Vector2

wasm = sys.platform == "emscripten"


class InputState:
    def __init__(self) -> None:
        self.mouse_pos = Vector2(0, 0)
        self.hitter = None
        self.focused = None


class RuntimeState:
    def __init__(self) -> None:
        self.while_count = 0
        self.going_down_for_quit = False
        self.number_of_players = 1
        self.captured = 0
        self.returned = 0


input_state = InputState()
runtime = RuntimeState()
