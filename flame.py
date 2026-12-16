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
from sound import *


class Flame(A):
    def update(self):
        if self.on == 1:
            self.weregoing = 1

            self.pressingbutton1 = 1
        else:
            self.pressingbutton1 = 0
            self.weregoing = 0
            self.framecount = 1
        # saber.stop()

        if (
            self.weregoing == 1
            or (self.weregoing == 0 and self.framecount < self.maxframe)
        ) and self.pressingbutton1 == 1:
            if game_state.whilecount % 5 == 0:
                saber.play(distance(game_state.focused, self))

            tmpangle = (
                math.pi + self.parent.gun3.angle
            )  # findangle(man.x, man.y, *realpos(mpx, mpy))#*to turn into tuple
            for i in range(
                0, int(70 * self.parent.scale / 32 * game_state.masterscale / 2)
            ):

                (self.parent.gun3.flamecross.x, self.parent.gun3.flamecross.y) = (
                    self.parent.x + math.sin(tmpangle) * i * 5,
                    self.parent.y + math.cos(tmpangle) * i * 5,
                )

                if isblack(
                    *scrpos(
                        self.parent.x + math.sin(tmpangle) * i * 5,
                        self.parent.y + math.cos(tmpangle) * i * 5,
                    )
                ):
                    # saberhit.play(distance(focused,self))#doesnt work nicely fixme
                    break

            self.scale *= game_state.masterscale

            self.firingstate = 1
            self.endx = self.parent.x + (self.framecount / self.maxframe) * (
                self.parent.gun3.flamecross.x - self.parent.x
            )
            self.endy = self.parent.y + (self.framecount / self.maxframe) * (
                self.parent.gun3.flamecross.y - self.parent.y
            )

            self.x = (self.endx + self.parent.x) / 2
            self.y = (self.endy + self.parent.y) / 2
            self.scale = distance2(self.endx, self.endy, self.parent.x, self.parent.y)
            self.angle = findangle(
                self.parent.x, self.parent.y, self.endx, self.endy
            )  # same as if used cross coordinates

            if self.framecount < self.maxframe:
                self.framecount += 1
            else:
                game_state.hitter = self.parent
                isblack(
                    *scrpos(self.endx, self.endy)
                )  # should be true#just here to get isblackobject output
                if (
                    game_state.isblackobject in game_state.bots
                    or game_state.isblackobject in game_state.opponents
                ):
                    if (
                        not [game_state.isblackobject, self.parent]
                        in game_state.listofdeaths
                    ):  # only add new deaths.
                        game_state.listofdeaths.append(
                            [game_state.isblackobject, self.parent]
                        )

            if self.redraw():
                self.image = self.original
                self.image = pygame.transform.scale(
                    self.image,
                    (int(self.parent.scale / 6 * 1.5), int(math.fabs(self.scale))),
                )

                self.image.fill(
                    (self.parent.rcolor, self.parent.gcolor, self.parent.bcolor), None
                )
                self.image = pygame.transform.rotate(
                    self.image, math.degrees(self.angle)
                )

            self.rect = self.image.get_rect()
            self.rect.center = scrpos(self.x, self.y)

            self.scale /= game_state.masterscale

        else:
            self.parent.hookhitcount = 0
            self.firingstate = 0
            self.x = self.parent.x
            self.y = self.parent.y  # ie inside the parent
            self.image = pygame.transform.scale(self.original, (0, 0))  # ie disappear
            self.rect = self.image.get_rect()
            self.rect.center = scrpos(self.x, self.y)
