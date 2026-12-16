from __future__ import division, absolute_import, print_function
from six.moves import range
from six.moves import input

import os, pygame, math, time, sys, socket, select, six.moves._thread, colorsys, random
from pygame.locals import *

sys.path.append(os.path.split(sys.path[0])[0])
from Net import *

if not pygame.font:
    print("Warning, fonts disabled")
if not pygame.mixer:
    print("Warning, sound disabled")
from utils import *
import game_state
from ob import Ob
from sound import Sound
from a import A


class Cross(A):
    def update(self):
        if self is game_state.man.cross:  # fixme, cross should stop being a sprite soon
            if self.parent.hook.firingstate == 0:
                self.x = game_state.man.x
                self.y = game_state.man.y
        if self.title == "cursor":
            (self.x, self.y) = realpos(game_state.mpx, game_state.mpy)
            self.scale = (
                game_state.focused.scale / 2
            )  # could cause problems with the two threads, due to setting scale somewhere in the middle....(mastersclae type problem)
        self.scale *= game_state.masterscale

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
        self.rect.center = scrpos(self.x, self.y)  #
        self.scale /= game_state.masterscale
