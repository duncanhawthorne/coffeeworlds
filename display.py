from __future__ import annotations

import os
import platform
import random
import pygame
from pygame import Vector2
from typing import TYPE_CHECKING

import config
import sound
from runtime import runtime, wasm

if TYPE_CHECKING:
    from components.base import Base


class Display:
    BLUR_OFF = 0
    BLUR_REQUESTED = 1
    BLUR_ACTIVE = 2
    BLUR_DURATION_FRAMES = 150
    BLUR_MASK_ALPHA = 100
    DEFAULT_MASK_ALPHA = 255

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
        self.camera_center = Vector2(0.0, 0.0)
        self._focused_screen_pos = Vector2(0.0, 0.0)
        self._blur_start_frame = 0
        self._background: pygame.Surface | None = None

    def initialize(self) -> None:
        if not wasm:
            os.environ["SDL_VIDEO_CENTERED"] = "1"  # hacky

        random.seed()
        sound.pre_init_audio()
        pygame.init()
        runtime.while_count = 0
        if wasm:
            self.resolution = (config.VIEWPORT_WIDTH, config.VIEWPORT_HEIGHT)
            self.small_resolution = self.resolution
        else:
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

        display_flags = 0 if wasm else pygame.RESIZABLE
        self.screen = pygame.display.set_mode(self.small_resolution, display_flags)
        if wasm:
            self.canvas = self.screen
        else:
            self.canvas = pygame.Surface(
                (config.VIEWPORT_WIDTH, config.VIEWPORT_HEIGHT)
            ).convert()
        self.update_viewport()
        self.fullscreen = False

        if not wasm:
            os.environ.pop("SDL_VIDEO_CENTERED", None)
            # os.environ["SDL_VIDEO_CENTERED"] = "" #hacky#dont need it to be centered from now on
            # area = display.screen.get_rect()
            pygame.display.set_caption("coffeeworlds")

            pygame.mouse.set_pos(
                pygame.display.get_surface().get_rect().width / 2,
                pygame.display.get_surface().get_rect().height / 2,
            )  # thanks pymike
            pygame.mouse.set_visible(0)
            # pygame.event.set_grab(1) #grab the mouse

        self.clock = pygame.time.Clock()
        self._setup_background()

    def _setup_background(self) -> None:
        """Create the semi-transparent background mask used for motion-blur trails."""
        # hack. use convert instead of convert_alpha to let later set whole surface alpha. pygame doesn't allow to do this when surface has per pixel alpha
        self._background = pygame.Surface(self.canvas.get_size()).convert()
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
                (runtime.while_count - self._blur_start_frame)
                / self.BLUR_DURATION_FRAMES,
            ),
        )
        return int(self.BLUR_MASK_ALPHA + (max_alpha - self.BLUR_MASK_ALPHA) * progress)

    def draw_frame(self, draw_list: list[Base]) -> None:
        """Update blur state, render all sprites onto the logical canvas, and flip the display."""
        if self.blur == self.BLUR_REQUESTED:
            self.blur = self.BLUR_ACTIVE
            self._blur_start_frame = runtime.while_count
        elif (
            self.blur == self.BLUR_ACTIVE
            and runtime.while_count - self._blur_start_frame > self.BLUR_DURATION_FRAMES
        ):
            self.blur = self.BLUR_OFF

        if self.needs_mask:
            self._background.set_alpha(self.blur_alpha(self.DEFAULT_MASK_ALPHA))
            self.canvas.blit(self._background, (0, 0))

        for sprite in draw_list:
            sprite.render()
            self.canvas.blit(sprite.image, sprite.rect)

        self._present_canvas()
        pygame.display.flip()

    def _present_canvas(self) -> None:
        """Scale and letterbox self.canvas onto self.screen when their sizes differ."""
        if self.canvas is self.screen:
            return

        rect = self.viewport_rect
        if rect.size != self.screen.get_size():
            self.screen.fill((0, 0, 0))

        if rect.size == self.canvas.get_size():
            self.screen.blit(self.canvas, rect.topleft)
        else:
            if self.scaled_surface is None:
                self.scaled_surface = pygame.Surface(rect.size).convert()
            pygame.transform.smoothscale(self.canvas, rect.size, self.scaled_surface)
            self.screen.blit(self.scaled_surface, rect.topleft)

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
        from input_handler import input_state
        from world import world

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
        from input_handler import input_state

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


display = Display()
