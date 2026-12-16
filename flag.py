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


class Flag(A):
    def update(self):

        if self.flagtaken == 1:
            self.x = self.holder.x + self.holder.scale / 2 / 2
            self.y = (
                self.holder.y - self.height() / 2
            )  # should be different to line above
            self.scale = self.holder.scale
        else:
            None
            self.scale = 30

        if True:  # self.redraw():	#redraw was buggy, probably a parent issue. fixme
            self.image = self.original
            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )  # line seems redundant

            self.image2 = self.original2
            self.image2 = pygame.transform.scale(
                self.image2, (int(self.scale), int(self.height()))
            )

            try:
                self.image2.fill(
                    (
                        255 - self.parent.rcolor,
                        255 - self.parent.gcolor,
                        255 - self.parent.bcolor,
                    ),
                    None,
                    BLEND_RGB_SUB,
                )
            except:
                print("requires pygame 1.8.1")
                sys.exit()  # fixme, put this back in

            self.image.blit(self.image2, (0, 0))

            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )
            self.flipstate = 1

        if self.flagtaken == 1:
            if math.pi < self.holder.gun.angle < 2 * math.pi:
                if self.flipstate == 1:
                    self.image = pygame.transform.flip(
                        self.image, 1, 0
                    )  # this will bug, due to flipping
                    self.flipstate = 0
                try:
                    self.x -= self.holder.scale / 2
                except:  # must be held by no one
                    None
            else:
                if self.flipstate == 0:
                    self.image = pygame.transform.flip(
                        self.image, 1, 0
                    )  # this will bug, due to flipping
                    self.flipstate = 1

        self.scale *= game_state.masterscale

        self.scalelast = self.scale

        self.rect = self.image.get_rect()
        self.rect.center = scrpos(self.x, self.y)  #
        self.scale /= game_state.masterscale
