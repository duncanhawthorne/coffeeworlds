from __future__ import annotations

import os
import platform
import pygame
import random
from pygame import Vector2
from typing import TYPE_CHECKING

import config
import sound
from runtime import runtime, wasm
from utils import Axis

if TYPE_CHECKING:
    from components.base import Base


class Display:
    BLUR_OFF = 0
    BLUR_REQUESTED = 1
    BLUR_ACTIVE = 2
    BLUR_DURATION = 2.5  # seconds (equivalent to 150 frames at 60 FPS)
    BLUR_MASK_ALPHA = 100
    DEFAULT_MASK_ALPHA = 255

    def __init__(self) -> None:
        self.blurring = False
        self.fullscreen = False
        self.small_resolution = None
        self.resolution = None
        self.screen = None
        self.window = None
        self.renderer = None
        self.texture = None
        self.canvas = None
        self.alpha_format = None
        self.viewport_rect = pygame.Rect(0, 0, 1, 1)
        self.blur = self.BLUR_OFF
        self.needs_mask = False
        self.camera_center = Vector2(0.0, 0.0)
        self._focused_screen_pos = Vector2(0.0, 0.0)
        self._blur_start_time = 0.0
        self._background: pygame.Surface | None = None

    def initialize(self) -> None:
        if not wasm:
            os.environ["SDL_VIDEO_CENTERED"] = "1"  # hacky
            os.environ["SDL_RENDER_SCALE_QUALITY"] = "1"

        random.seed()
        sound.pre_init_audio()
        pygame.init()
        runtime.elapsed_time = 0.0
        if wasm:
            self.resolution = (config.VIEWPORT_WIDTH, config.VIEWPORT_HEIGHT)
            self.small_resolution = self.resolution
            self.screen = pygame.display.set_mode(self.small_resolution, 0)
            self.canvas = self.screen
        else:
            from pygame._sdl2.video import Renderer, Texture, Window

            try:
                display_info = pygame.display.Info()
                self.resolution = (
                    int(display_info.current_w),
                    int(display_info.current_h),
                )
            except pygame.error as exc:
                raise RuntimeError(
                    f"Failed to initialize pygame display: {exc}"
                ) from exc

            resolution_width, resolution_height = self.resolution
            scale = min(
                config.WINDOW_SCALE,
                config.MAX_WINDOW_WIDTH / resolution_width,
                config.MAX_WINDOW_HEIGHT / resolution_height,
            )
            self.small_resolution = (
                int(resolution_width * scale),
                int(resolution_height * scale),
            )

            self.window = Window(
                "coffeeworlds", size=self.small_resolution, resizable=True
            )
            self.renderer = Renderer(self.window, accelerated=1)
            self.renderer.logical_size = (
                config.VIEWPORT_WIDTH,
                config.VIEWPORT_HEIGHT,
            )
            self.canvas = pygame.Surface(
                (config.VIEWPORT_WIDTH, config.VIEWPORT_HEIGHT), 0, 32
            )
            self.alpha_format = pygame.Surface((1, 1), pygame.SRCALPHA, 32)
            self.texture = Texture(
                self.renderer,
                (config.VIEWPORT_WIDTH, config.VIEWPORT_HEIGHT),
                streaming=True,
            )

        self.update_viewport()
        self.fullscreen = False

        if not wasm:
            os.environ.pop("SDL_VIDEO_CENTERED", None)
            pygame.mouse.set_pos(
                self.small_resolution[0] / 2,
                self.small_resolution[1] / 2,
            )  # thanks pymike
            pygame.mouse.set_visible(0)

        self._setup_background()

    def _setup_background(self) -> None:
        """Create the semi-transparent background mask used for motion-blur trails."""
        # hack. use convert instead of convert_alpha to let later set whole surface alpha. pygame doesn't allow to do this when surface has per pixel alpha
        self._background = pygame.Surface(self.canvas.get_size()).convert(self.canvas)
        self._background.fill((250, 250, 250))

        self.blurring = True
        self.blur = self.BLUR_OFF

    def blur_alpha(self, max_alpha: int = 255) -> int:
        """Return the current blur alpha, ramping linearly from BLUR_MASK_ALPHA to max_alpha."""
        if self.blur != self.BLUR_ACTIVE:
            return max_alpha
        progress = min(
            1.0,
            max(
                0.0,
                (runtime.elapsed_time - self._blur_start_time) / self.BLUR_DURATION,
            ),
        )
        return int(self.BLUR_MASK_ALPHA + (max_alpha - self.BLUR_MASK_ALPHA) * progress)

    def draw_frame(self, draw_list: list[Base]) -> None:
        """Update blur state, render all sprites onto the logical canvas, and flip the display."""
        if self.blur == self.BLUR_REQUESTED:
            self.blur = self.BLUR_ACTIVE
            self._blur_start_time = runtime.elapsed_time
        elif (
            self.blur == self.BLUR_ACTIVE
            and runtime.elapsed_time - self._blur_start_time > self.BLUR_DURATION
        ):
            self.blur = self.BLUR_OFF

        if self.needs_mask:
            self._background.set_alpha(self.blur_alpha(self.DEFAULT_MASK_ALPHA))
            self.canvas.blit(self._background, (0, 0))
        elif config.DEBUG_DRAW_ROADMAP:
            self.canvas.fill((250, 250, 250))

        from world import world

        for sprite in draw_list:
            sprite.render()
            self.canvas.blit(sprite.image, sprite.rect)
            if (
                config.DEBUG_DRAW_ROADMAP
                and sprite is world.visual_map
                and world.roadmap is not None
            ):
                world.roadmap.draw_debug(self.canvas)

        if self.renderer is not None and self.texture is not None:
            self.texture.update(self.canvas)
            self.renderer.draw_color = (0, 0, 0, 255)
            self.renderer.clear()
            self.renderer.blit(self.texture)
            self.renderer.present()
        else:
            pygame.display.flip()

    def update_viewport(self) -> None:
        if self.canvas is None:
            return
        if self.window is not None:
            window_w, window_h = self.window.size
        elif self.screen is not None:
            window_w, window_h = self.screen.get_size()
        else:
            return
        canvas_w, canvas_h = self.canvas.get_size()
        scale = min(window_w / canvas_w, window_h / canvas_h)
        scaled_w = max(1, round(canvas_w * scale))
        scaled_h = max(1, round(canvas_h * scale))
        offset_x = (window_w - scaled_w) // 2
        offset_y = (window_h - scaled_h) // 2
        self.viewport_rect = pygame.Rect(offset_x, offset_y, scaled_w, scaled_h)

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
        elif self.window is not None:
            if not self.fullscreen:
                self.fullscreen = True
                pygame.event.set_grab(True)
                self.window.set_fullscreen(True)
            else:
                self.fullscreen = False
                pygame.event.set_grab(False)
                self.window.set_windowed()
                self.window.size = self.small_resolution
            self.update_viewport()

    def _camera_center(self, axis: Axis) -> tuple[float, float]:
        from input_handler import input_state
        from world import world

        area = self.canvas.get_rect()
        if axis is Axis.X:
            tmpdist = (
                input_state.mouse_pos.x - self._focused_screen_pos.x
            ) / 4  # so it moves with the mouse
            newpos = input_state.focused.pos.x + tmpdist
            half_world = world.collision_map.width() / 2
            half_area = area.width / 2
        else:
            tmpdist = (input_state.mouse_pos.y - self._focused_screen_pos.y) / 4
            newpos = input_state.focused.pos.y + tmpdist
            half_world = world.collision_map.height() / 2
            half_area = area.height / 2

        if half_world <= half_area:
            center = 0.0
        elif -(newpos - half_world) <= half_area:  # so it is block from going off the map
            center = half_world - half_area
        elif newpos - (-half_world) <= half_area:
            center = -half_world + half_area
        else:
            center = newpos
        return center, half_area

    def scr_pos_2(self, value: float, axis: Axis) -> float:
        area_tmp = self.canvas.get_rect()
        if axis is Axis.X:
            return value - self.camera_center.x + area_tmp.width / 2
        return value - self.camera_center.y + area_tmp.height / 2

    def real_pos_2(self, value: float, axis: Axis) -> float:
        area = self.canvas.get_rect()
        if axis is Axis.X:
            return value + self.camera_center.x - area.width / 2
        return value + self.camera_center.y - area.height / 2

    def update_camera(self) -> None:
        from input_handler import input_state

        cx, half_w = self._camera_center(Axis.X)
        cy, half_h = self._camera_center(Axis.Y)
        self.camera_center.update(cx, cy)
        self._focused_screen_pos.update(
            input_state.focused.pos.x - cx + half_w,
            input_state.focused.pos.y - cy + half_h,
        )

    def scr_pos(self, pos: Vector2) -> Vector2:
        return Vector2(self.scr_pos_2(pos.x, Axis.X), self.scr_pos_2(pos.y, Axis.Y))

    def real_pos(self, pos: Vector2) -> Vector2:
        return Vector2(self.real_pos_2(pos.x, Axis.X), self.real_pos_2(pos.y, Axis.Y))


display = Display()
