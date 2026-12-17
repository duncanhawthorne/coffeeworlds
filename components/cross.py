from __future__ import division, absolute_import, print_function

import pygame
from pygame.locals import BLEND_RGB_SUB
from six.moves import input
from six.moves import range

import game_state
from .a import A
from utils import real_pos, scr_pos


class Cross(A):
    def update(self):
        if self is game_state.man.cross:  # fixme, cross should stop being a sprite soon
            if self.parent.hook.firingstate == 0:
                self.x = game_state.man.x
                self.y = game_state.man.y
        if self.title == "cursor":
            self.x, self.y = real_pos(game_state.mpx, game_state.mpy)
            self.scale = (
                game_state.focused.scale / 2
            )  # could cause problems with the two threads, due to setting scale somewhere in the middle....(mastersclae type problem)
        self.scale *= game_state.master_scale

        if self.redraw():
            self.image = self.original
            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )
            if self.title == "cursor":
                self.image.fill(
                    (
                        255 - game_state.focused.rcolor,
                        255 - game_state.focused.gcolor,
                        255 - game_state.focused.bcolor,
                    ),
                    None,
                    BLEND_RGB_SUB,
                )  # awesome, just changes the non transparent colors#

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.x, self.y)  #
        self.scale /= game_state.master_scale
