import platform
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

    def toggle_fullscreen(self) -> None:
        if wasm:
            doc = platform.window.document
            if doc.fullscreenElement:
                doc.exitFullscreen()
                self.fullscreen = False
            else:
                doc.documentElement.requestFullscreen()
                self.fullscreen = True
        elif not self.fullscreen:
            self.fullscreen = True
            pygame.event.set_grab(True)
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            self.update_viewport()
        else:
            self.fullscreen = False
            pygame.event.set_grab(False)
            self.screen = pygame.display.set_mode(
                self.small_resolution, pygame.RESIZABLE
            )
            self.update_viewport()

    def _camera_center(self, coord: str) -> tuple[float, float]:
        area = self.canvas.get_rect()
        if coord == "x":
            tmpdist = (
                input_state.mouse_pos.x - self._focused_screen_pos.x
            ) / 4  # so it moves with the mouse
            newpos = input_state.focused.pos.x + tmpdist
            half_world = world.collision_map.rect.width / 2
            half_area = area.width / 2
        else:
            tmpdist = (input_state.mouse_pos.y - self._focused_screen_pos.y) / 4
            newpos = input_state.focused.pos.y + tmpdist
            half_world = world.collision_map.rect.height / 2
            half_area = area.height / 2

        if -(newpos - half_world) <= half_area:  # so it is block from going off the map
            center = half_world - half_area
        elif newpos - (-half_world) <= half_area:
            center = -half_world + half_area
        else:
            center = newpos
        return center, half_area

    def scr_pos_2(self, value: float, coord_tmp: str) -> float:
        area_tmp = self.canvas.get_rect()
        if coord_tmp == "x":
            return value - self.camera_center.x + area_tmp.width / 2
        return value - self.camera_center.y + area_tmp.height / 2

    def real_pos_2(self, value: float, coord: str) -> float:
        area = self.canvas.get_rect()
        if coord == "x":
            return value + self.camera_center.x - area.width / 2
        return value + self.camera_center.y - area.height / 2

    def update_camera(self) -> None:
        cx, half_w = self._camera_center("x")
        cy, half_h = self._camera_center("y")
        self.camera_center.update(cx, cy)
        self._focused_screen_pos.update(
            input_state.focused.pos.x - cx + half_w,
            input_state.focused.pos.y - cy + half_h,
        )

    def scr_pos(self, pos: Vector2) -> Vector2:
        return Vector2(self.scr_pos_2(pos.x, "x"), self.scr_pos_2(pos.y, "y"))

    def real_pos(self, pos: Vector2) -> Vector2:
        return Vector2(self.real_pos_2(pos.x, "x"), self.real_pos_2(pos.y, "y"))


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
