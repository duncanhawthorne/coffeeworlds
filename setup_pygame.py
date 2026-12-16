from __future__ import division, absolute_import, print_function

import colorsys
import math
import os
import pygame
import random
import select
import socket
import sys
import time
from pygame.locals import *
from six.moves import input
from six.moves import range

sys.path.append(os.path.split(sys.path[0])[0])

if not pygame.font:
    print("Warning, fonts disabled")
if not pygame.mixer:
    print("Warning, sound disabled")
from a import A
import game_state


def setup_pygame():
    gametmp = "bob"

    os.environ["SDL_VIDEO_CENTERED"] = "1"  # hacky

    random.seed()
    pygame.init()
    game_state.whilecount = 0
    try:
        display = pygame.display.Info()
        game_state.resolution = (int(display.current_w), int(display.current_h))
        resolution_width, resolution_height = game_state.resolution
        scale = min(2.0 / 3.0, 1280.0 / resolution_width, 720.0 / resolution_height)
        game_state.smallresolution = (
            int(resolution_width * scale),
            int(resolution_height * scale),
        )
    except:
        print("requires pygame 1.8.1")
        sys.exit()
    game_state.screen = pygame.display.set_mode(
        game_state.smallresolution, pygame.RESIZABLE
    )
    game_state.fullscreen = 0

    os.environ.pop("SDL_VIDEO_CENTERED", None)
    # os.environ["SDL_VIDEO_CENTERED"] = "" #hacky#dont need it to be centered from now on
    # area = game_state.screen.get_rect()
    pygame.display.set_caption(gametmp)

    pygame.mouse.set_pos(
        pygame.display.get_surface().get_rect().width / 2,
        pygame.display.get_surface().get_rect().height / 2,
    )  # thanks pymike
    pygame.mouse.set_visible(0)
    # pygame.event.set_grab(1) #grab the mouse

    game_state.clock = pygame.time.Clock()
