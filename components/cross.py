from __future__ import division, absolute_import, print_function

import pygame
from pygame.locals import BLEND_RGB_SUB
from six.moves import input
from six.moves import range

from game_state import input_state, world
from utils import real_pos, scr_pos
from .base import Base


class Cross(Base):
    def update(self):
        if self is world.man.cross:  # fixme, cross should stop being a sprite soon
            if self.parent.hook.firingstate == 0:
                self.x = world.man.x
                self.y = world.man.y
        if self.title == "cursor":
            self.x, self.y = real_pos(input_state.mpx, input_state.mpy)
            self.scale = (
                input_state.focused.scale / 2
            )  # could cause problems with the two threads, due to setting scale somewhere in the middle....(mastersclae type problem)
        self.scale *= world.master_scale

        if self.redraw():
            self.image = self.original
            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )
            if self.title == "cursor":
                self.image.fill(
                    (
                        255 - input_state.focused.rcolor,
                        255 - input_state.focused.gcolor,
                        255 - input_state.focused.bcolor,
                    ),
                    None,
                    BLEND_RGB_SUB,
                )  # awesome, just changes the non transparent colors#

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.x, self.y)  #
        self.scale /= world.master_scale
