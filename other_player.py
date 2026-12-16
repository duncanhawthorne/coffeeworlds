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
from utils import *
import game_state
from man import Man


class Otherplayer(Man):
    def update(self):
        self.scale *= (
            game_state.masterscale
        )  # could cause problems with the two threads, due to setting scale somewhere in the middle....

        self.updatecolor()

        if self.redraw():
            self.image = self.original
            try:
                pygame.draw.circle(
                    self.image,
                    (self.rcolor, self.gcolor, self.bcolor),
                    (int(self.origwidth / 2), int(self.origheight / 2)),
                    int(self.origwidth * 0.4 + 1),
                    0,
                )
            except:
                pass
            # dont understnad why this is needed
            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )  # sadly locks everyhting to being squares

        if self.timesinceupdate != 0:  # incase the server is slow
            self.x += self.xv * self.t
            self.y += self.yv * self.t
        self.timesinceupdate += 1
        self.rect = self.image.get_rect()
        self.rect.center = scrpos(self.x, self.y)  #
        self.scale /= game_state.masterscale
