from __future__ import division, absolute_import, print_function

import os
import random
import sys

import pygame
from six.moves import input
from six.moves import range

import config
from game_state import display, runtime


def initialize():
    gametmp = "bob"

    os.environ["SDL_VIDEO_CENTERED"] = "1"  # hacky

    random.seed()
    pygame.init()
    runtime.while_count = 0
    try:
        display_info = pygame.display.Info()
        display.resolution = (int(display_info.current_w), int(display_info.current_h))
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
    display.screen = pygame.display.set_mode(display.small_resolution, pygame.RESIZABLE)
    display.fullscreen = 0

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
