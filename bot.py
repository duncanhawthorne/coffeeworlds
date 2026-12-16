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


class Bot(Man):
    def preupdate(self):
        self.c, self.d = self.target.x, self.target.y

        if self.touching == 0:  # youve only got there once youve left a wall
            if self.targetfound == 1:
                None
                if distance(self, self.target) <= 30:
                    self.targetfound = 0

        if self.touching == 0 or self.targetfound == 0:
            if (
                len(self.flagbag) != 0
            ):  # so updates if get new flag#should only do this once, as soon as disconnects from wall
                # self.targetfound == 0
                self.target = self.init
                self.targetfound = 1
                self.touching = 0

        if self.touching == 0 or self.targetfound == 0:
            if game_state.whilecount >= 10:  # littel start up hack
                if (
                    self.flag.x != self.init.x or self.flag.y != self.init.y
                ):  # go and rescue your flag, higher priority (ie later) than capturing enemy's flag
                    # should be your flag but rather the network image of your flag?
                    if self.flag.flagtaken == 1:
                        self.target = self.flag.holder
                    else:
                        self.target = self.flag
                    self.targetfound = 1
                    self.touching = 0  # to break off objects

        if self.targetfound == 0:  # and 1==2:

            possibles = [[], []]
            for player in game_state.players:
                if not player is self:
                    possibles[0].append(player)
                    possibles[0].append(player.flag)

            for item in possibles[0]:
                possibles[1].append(distance(item, self))

            # fixme all nonsense, not even comparing distances#####THIS IS A SERIOUS FIXME
            for i in range(len(possibles[1])):
                if order(possibles[1][i], possibles[1]) == 1:
                    self.target = possibles[0][i]

            if self.target == game_state.man:  # bodge safety
                self.target = game_state.man.fixed

            self.targetfound = 1
            self.touching = 2

        if self.touching == 2:
            if self.touchingcount >= 4:
                self.touching = 0
            self.touchingcount += 1

        else:
            self.touchingcount = 0

        if self.touching == 0:
            if (
                self.hashitlastt == 1
                or self.hashitlastb == 1
                or self.hashitlastl == 1
                or self.hashitlastr == 1
            ):
                chooseclock(self)
                self.best.x = self.x
                self.best.y = self.y
                self.touching = 1

        if self.hashitlastt == 1:
            if self.d - self.y > 0:
                if distance2(self.x, self.y, self.c, self.d) < distance2(
                    self.best.x, self.best.y, self.c, self.d
                ):
                    self.touching = 2
        if self.hashitlastb == 1:
            if self.d - self.y < 0:
                if distance2(self.x, self.y, self.c, self.d) < distance2(
                    self.best.x, self.best.y, self.c, self.d
                ):
                    self.touching = 2
        if self.hashitlastl == 1:
            if self.c - self.x > 0:
                if distance2(self.x, self.y, self.c, self.d) < distance2(
                    self.best.x, self.best.y, self.c, self.d
                ):
                    self.touching = 2
        if self.hashitlastr == 1:
            if self.c - self.x < 0:
                if distance2(self.x, self.y, self.c, self.d) < distance2(
                    self.best.x, self.best.y, self.c, self.d
                ):
                    self.touching = 2

        if self.touching == 1:
            bob = 0
            None
            if distance2(self.x, self.y, self.c, self.d) < distance2(
                self.best.x, self.best.y, self.c, self.d
            ):
                self.best.x = self.x
                self.best.y = self.y
            a, b = findnext(self)
            # debugdraw(a, b)
            self.angle = findangle(self.x, self.y, a, b)

            # self.xf += 70*math.sin(self.angle)*20/200*2*3/20
            # self.yf += 70*math.cos(self.angle)*20/200*2*3/20
            self.xv = 70 * math.sin(self.angle) * 20 / 200 * 2 * 3
            self.yv = 70 * math.cos(self.angle) * 20 / 200 * 2 * 3

        # role around
        else:
            self.angle = findangle(self.x, self.y, self.c, self.d)
            if distance(self, self.target) <= 100:  # only slows down when gets close
                bob = 0
                ##self.xf += 70*math.sin(self.angle)*distance2(self.c, self.d, self.x, self.y)/200/2/20
                ##self.yf += 70*math.cos(self.angle)*distance2(self.c, self.d, self.x, self.y)/200/2/20
                self.xv = (
                    70
                    * math.sin(self.angle)
                    * distance2(self.c, self.d, self.x, self.y)
                    / 200
                    / 2
                )
                self.yv = (
                    70
                    * math.cos(self.angle)
                    * distance2(self.c, self.d, self.x, self.y)
                    / 200
                    / 2
                )
            else:
                bob = 0
                ##self.xf += 70*math.sin(self.angle)*2/2/20
                ##self.yf += 70*math.cos(self.angle)*2/2/20
                self.xv = 70 * math.sin(self.angle) * 2 / 2
                self.yv = 70 * math.cos(self.angle) * 2 / 2

        if bob == 0:
            self.modifiedx = 1
            self.modifiedy = 1

        self.gun.angle = math.pi + findangle(self.x, self.y, self.c, self.d)
        self.b.yf += 22 * game_state.man.scale / 100 * game_state.masterscale

        if self.target in game_state.players:
            if (
                game_state.whilecount // 10 - game_state.whilecount / 10 == 0
            ):  # not such rapid firing
                if self.b.hashit == 1:  # make sure in sync
                    self.b.explodecount = 0
                    self.b.explosive = 0
                    pistolfire.play(distance(self, game_state.man))
                    self.b.hashit = 0
                    self.b.angle = self.gun.angle
                    self.b.x = int(self.x)
                    self.b.y = int(self.y)
                    self.b.xv = (
                        int(500 * -math.sin(self.gun.angle) * (self.scale / 100))
                        * game_state.masterscale
                        + self.xvlast
                    )

                    self.b.yv = (
                        int(500 * -math.cos(self.gun.angle) * (self.scale / 100))
                        * game_state.masterscale
                        + self.yvlast
                    )  # possible fix me, changed from self.b.scale

                    self.b.modifiedx = 1
                    self.b.modifiedy = 1
