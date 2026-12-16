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


class Hook(A):
    def update(self):
        if (
            self.weregoing == 1
            or (self.weregoing == 0 and self.framecount < self.maxframe)
        ) and self.pressingbutton3 == 1:
            self.scale *= game_state.masterscale

            self.firingstate = 1
            self.endx = self.parent.x + (self.framecount / self.maxframe) * (
                self.parent.cross.x - self.parent.x
            )
            self.endy = self.parent.y + (self.framecount / self.maxframe) * (
                self.parent.cross.y - self.parent.y
            )

            self.x = (self.endx + self.parent.x) / 2
            self.y = (self.endy + self.parent.y) / 2
            self.scale = distance2(self.endx, self.endy, self.parent.x, self.parent.y)
            # print self.scale
            self.angle = findangle(
                self.parent.x, self.parent.y, self.endx, self.endy
            )  # same as if used cross coordinates

            try:  # crash if too big
                self.otherscale = 600 / (self.scale - 1) + 1
            except:
                self.otherscale = 600

            if self.redraw():
                self.image = self.original
                try:
                    self.image = pygame.transform.scale(
                        self.image,
                        (
                            int(
                                math.fabs(
                                    int(
                                        self.otherscale
                                        * (
                                            self.parent.scale
                                            * 5
                                            * game_state.masterscale
                                            / self.parent.origheight
                                        )
                                    )
                                    + 1
                                )
                            ),
                            int(math.fabs(self.scale)),
                        ),
                    )

                except:
                    self.image = pygame.transform.scale(
                        self.image, (50, math.fabs(self.scale))
                    )  # pygame crash if you scale too big

                self.image.fill(
                    (self.parent.rcolor, self.parent.gcolor, self.parent.bcolor), None
                )
                self.image = pygame.transform.rotate(
                    self.image, math.degrees(self.angle)
                )

            self.rect = self.image.get_rect()
            self.rect.center = scrpos(self.x, self.y)
            if self.framecount < self.maxframe:
                self.framecount += 1
            if self.framecount == self.maxframe:
                if self.parent.hookhitcount == 1:
                    hookfire.stop()
                    hookhit.play(distance(self, game_state.man))
                    self.parent.hookhitcount = 2
                if self.parent.hookhitcount == 0:
                    self.parent.hookhitcount = 1

            self.scale /= game_state.masterscale

        else:
            self.parent.hookhitcount = 0
            self.firingstate = 0
            self.x = self.parent.x
            self.y = self.parent.y  # ie inside the parent
            self.image = pygame.transform.scale(self.original, (0, 0))  # ie disappear
            self.rect = self.image.get_rect()
            self.rect.center = scrpos(self.x, self.y)
