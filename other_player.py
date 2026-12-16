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
                None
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
