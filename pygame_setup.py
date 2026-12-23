import os
import random

import pygame

import config
from display import display
from game_state import runtime, wasm


def initialize() -> None:

    if not wasm:
        os.environ["SDL_VIDEO_CENTERED"] = "1"  # hacky

    random.seed()
    if wasm:
        pygame.mixer.pre_init(44100, -16, 2, 2048)
    pygame.init()
    runtime.while_count = 0
    if wasm:
        display.resolution = (config.VIEWPORT_WIDTH, config.VIEWPORT_HEIGHT)
        display.small_resolution = display.resolution
    else:
        try:
            display_info = pygame.display.Info()
            display.resolution = (
                int(display_info.current_w),
                int(display_info.current_h),
            )
        except pygame.error as exc:
            raise RuntimeError(f"Failed to initialize pygame display: {exc}") from exc

        resolution_width, resolution_height = display.resolution
        scale = min(
            config.WINDOW_SCALE,
            config.MAX_WINDOW_WIDTH / resolution_width,
            config.MAX_WINDOW_HEIGHT / resolution_height,
        )
        display.small_resolution = (
            int(resolution_width * scale),
            int(resolution_height * scale),
        )

    display_flags = 0 if wasm else pygame.RESIZABLE
    display.screen = pygame.display.set_mode(display.small_resolution, display_flags)
    if wasm:
        display.canvas = display.screen
    else:
        display.canvas = pygame.Surface(
            (config.VIEWPORT_WIDTH, config.VIEWPORT_HEIGHT)
        ).convert()
    display.update_viewport()
    display.fullscreen = False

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

    display.clock = pygame.time.Clock()
