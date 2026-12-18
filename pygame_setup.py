import os
import pygame
import random
import sys

import config
from game_state import display, runtime, wasm


def initialize():
    gametmp = "bob"

    if not wasm:
        os.environ["SDL_VIDEO_CENTERED"] = "1"  # hacky

    random.seed()
    pygame.init()
    runtime.while_count = 0
    if wasm:
        display.resolution = (config.MAX_WINDOW_WIDTH, config.MAX_WINDOW_HEIGHT)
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
    else:
        try:
            display_info = pygame.display.Info()
            display.resolution = (
                int(display_info.current_w),
                int(display_info.current_h),
            )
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
        except:
            print("crash on initialize pygame display info")
            sys.exit()

    display_flags = 0 if wasm else pygame.RESIZABLE
    display.screen = pygame.display.set_mode(display.small_resolution, display_flags)
    display.fullscreen = 0

    if not wasm:
        os.environ.pop("SDL_VIDEO_CENTERED", None)
        # os.environ["SDL_VIDEO_CENTERED"] = "" #hacky#dont need it to be centered from now on
        # area = display.screen.get_rect()
        pygame.display.set_caption(gametmp)

        pygame.mouse.set_pos(
            pygame.display.get_surface().get_rect().width / 2,
            pygame.display.get_surface().get_rect().height / 2,
        )  # thanks pymike
        pygame.mouse.set_visible(0)
        # pygame.event.set_grab(1) #grab the mouse

    display.clock = pygame.time.Clock()
