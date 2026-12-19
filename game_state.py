import sys

wasm = sys.platform == "emscripten"


class World:
    def __init__(self) -> None:
        self.master_scale = 1
        self.clones = []
        self.front = None
        self.back = None
        self.man = None
        self.cursor = None
        self.grounds = []
        self.home = []
        self.bots = []
        self.opponents = []
        self.players = []
        self.list_of_deaths = []
        self.hearts = []


class Display:
    def __init__(self) -> None:
        self.blurring = False
        self.fullscreen = False
        self.small_resolution = None
        self.resolution = None
        self.screen = None
        self.clock = None
        self.blur = 0
        self.needs_mask = False
        self.d_sprite_list = []
        self.sprite_list = []


class InputState:
    def __init__(self) -> None:
        self.mpx = 0
        self.mpy = 0
        self.hitter = None
        self.is_black_object = None
        self.focused = None
        self.gun_for_motion_tracking = None


class RuntimeState:
    def __init__(self) -> None:
        self.while_count = 0
        self.going_down_for_quit = False
        self.number_of_players = 1
        self.captured = 0
        self.returned = 0


world = World()
display = Display()
input_state = InputState()
runtime = RuntimeState()
