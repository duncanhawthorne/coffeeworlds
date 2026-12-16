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


class Laser(A):
    def update(self):
        if self.on == 1 and self.onlast == 0:

            self.start = Ob()
            if self.lasercount == 0:
                laserfire.play(distance(self, game_state.focused))
                self.start.x = self.parent.x
                self.start.y = self.parent.y
                self.tmpangle = math.pi + self.parent.gun.angle
                self.secondfirecount = 0
                self.reachedi = 0
            if self.lasercount == 1:  # for bounces
                self.start.x = self.parent.gun2.laser0.rememberedx
                self.start.y = self.parent.gun2.laser0.rememberedy
                if (self.parent.gun2.laser0.tmpangle) % (
                    2 * math.pi
                ) <= math.pi + math.pi / 4 and (self.parent.gun2.laser0.tmpangle) % (
                    2 * math.pi
                ) >= math.pi - math.pi / 4:
                    self.tmpangle = math.pi - (self.parent.gun2.laser0.tmpangle - 0)
                # print "top"
                elif (math.pi + self.parent.gun2.laser0.tmpangle) % (
                    2 * math.pi
                ) <= math.pi / 2 + math.pi / 4 and (
                    math.pi + self.parent.gun2.laser0.tmpangle
                ) % (
                    2 * math.pi
                ) >= math.pi / 2 - math.pi / 4:
                    self.tmpangle = (
                        math.pi
                        + 3 / 2 * math.pi
                        + (3 * math.pi / 2 - self.parent.gun2.laser0.tmpangle)
                    )
                # print "left"
                elif (math.pi + self.parent.gun2.laser0.tmpangle) % (
                    2 * math.pi
                ) <= math.pi + math.pi / 4 and (
                    math.pi + self.parent.gun2.laser0.tmpangle
                ) % (
                    2 * math.pi
                ) >= math.pi - math.pi / 4:
                    self.tmpangle = (
                        math.pi + math.pi + (math.pi - self.parent.gun2.laser0.tmpangle)
                    )
                # print "bottom"
                elif (math.pi + self.parent.gun2.laser0.tmpangle) % (
                    2 * math.pi
                ) <= 3 / 2 * math.pi + math.pi / 4 and (
                    math.pi + self.parent.gun2.laser0.tmpangle
                ) % (
                    2 * math.pi
                ) >= 3 / 2 * math.pi - math.pi / 4:
                    # print "right"
                    self.tmpangle = (
                        3 / 2 * math.pi - self.parent.gun2.laser0.tmpangle + math.pi / 2
                    )
                else:
                    # print (self.parent.gun2.laser0.tmpangle) % (2*math.pi)
                    print("this shoudnt have happened")
                    self.tmpangle = math.pi / 2

            for i in range(
                0, int(70 * self.parent.scale / 32 * game_state.masterscale * 1.5)
            ):

                self.weregoing = 0
                self.framecount = 1
                (self.lasercross.x, self.lasercross.y) = (
                    self.start.x + math.sin(self.tmpangle) * i * 5,
                    self.start.y + math.cos(self.tmpangle) * i * 5,
                )
                self.reachedi = i

                if isblack(*scrpos(self.lasercross.x, self.lasercross.y)):
                    break

                else:
                    self.rememberedx, self.rememberedy = (
                        self.lasercross.x,
                        self.lasercross.y,
                    )

            self.on = 0
        self.onlast = self.on

        self.maxframe = 3

        if self.weregoing == 1 or (
            self.weregoing == 0 and self.framecount < self.maxframe + 1
        ):  # and self.pressingbutton1 == 1:

            self.scale *= game_state.masterscale

            self.firingstate = 1
            self.endx = self.start.x + (self.framecount / self.maxframe) * (
                self.lasercross.x - self.start.x
            )
            self.endy = self.start.y + (self.framecount / self.maxframe) * (
                self.lasercross.y - self.start.y
            )

            self.x = (self.endx + self.start.x) / 2
            self.y = (self.endy + self.start.y) / 2
            self.scale = distance2(self.endx, self.endy, self.start.x, self.start.y)
            self.angle = findangle(
                self.start.x, self.start.y, self.endx, self.endy
            )  # same as if used cross coordinates

            if self.framecount == self.maxframe:
                if self.lasercount == 0:
                    if self.secondfirecount == 0:
                        if isblack(*scrpos(self.endx, self.endy)):
                            self.parent.gun2.laser1.on = 1
                            self.secondfirecount = 1
            if self.framecount < self.maxframe + 1:
                self.framecount += 1
            else:  # can never get here? fixme#we must be able to, as it runs this bit, but how?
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
                    self.image, (int(self.parent.scale / 6), int(math.fabs(self.scale)))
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
