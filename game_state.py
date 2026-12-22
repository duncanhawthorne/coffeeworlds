import pygame
import sys
from pygame import Vector2

wasm = sys.platform == "emscripten"


class World:
    def __init__(self) -> None:
        self.clones = []
        self.visual_map = None
        self.collision_map = None
        self.man = None
        self.cursor = None
        self.solids = []
        self.man_and_bots = []
        self.bots = []
        self.potential_opponents = []
        self.players = []
        self.list_of_deaths = []
        self.hearts = []


class Display:
    BLUR_OFF = 0
    BLUR_REQUESTED = 1
    BLUR_ACTIVE = 2

    def __init__(self) -> None:
        self.blurring = False
        self.fullscreen = False
        self.small_resolution = None
        self.resolution = None
        self.screen = None
        self.canvas = None
        self.scaled_surface = None
        self.viewport_rect = pygame.Rect(0, 0, 1, 1)
        self.clock = None
        self.blur = self.BLUR_OFF
        self.needs_mask = False
        self.draw_list = []
        self.update_list = []
        self.camera_center = Vector2(0.0, 0.0)
        self._focused_screen_pos = Vector2(0.0, 0.0)

    def update_viewport(self) -> None:
        if self.screen is None or self.canvas is None:
            return
        window_w, window_h = self.screen.get_size()
        canvas_w, canvas_h = self.canvas.get_size()
        scale = min(window_w / canvas_w, window_h / canvas_h)
        scaled_w = max(1, round(canvas_w * scale))
        scaled_h = max(1, round(canvas_h * scale))
        offset_x = (window_w - scaled_w) // 2
        offset_y = (window_h - scaled_h) // 2
        self.viewport_rect = pygame.Rect(offset_x, offset_y, scaled_w, scaled_h)
        self.scaled_surface = None

    def window_to_canvas_pos(self, pos: tuple[int, int]) -> Vector2:
        if self.canvas is None:
            return Vector2(float(pos[0]), float(pos[1]))
        rect = self.viewport_rect
        canvas_w, canvas_h = self.canvas.get_size()
        cx = (pos[0] - rect.x) * canvas_w / rect.width
        cy = (pos[1] - rect.y) * canvas_h / rect.height
        cx = max(0.0, min(float(canvas_w), cx))
        cy = max(0.0, min(float(canvas_h), cy))
        return Vector2(cx, cy)


class InputState:
    def __init__(self) -> None:
        self.mouse_pos = Vector2(0, 0)
        self.hitter = None
        self.is_black_object = None
        self.focused = None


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
