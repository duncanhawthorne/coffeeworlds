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
from six.moves import range

sys.path.append(os.path.split(sys.path[0])[0])

if not pygame.font:
    print("Warning, fonts disabled")
if not pygame.mixer:
    print("Warning, sound disabled")
from utils import *
import game_state
from ob import Ob
from sound import Sound
import utils


class A(pygame.sprite.Sprite, Ob):
    """Base class defining all the objects"""

    def pyname(self):
        result = []
        for module_name in ("__main__", "client", __name__):
            module = sys.modules.get(module_name)
            if module is not None:
                for item, value in vars(module).items():
                    if value is self and item not in result:
                        result.append(item)
        return result

    def width(self):
        return self.scale

    def height(self):
        return self.scale / self.origwidth * self.origheight

    def redraw(self):
        if self.rescale() or self.recolor() or self.reangle():
            result = True
        else:
            result = False
        return result

    def reangle(self):
        try:
            if self.angle != self.anglel:
                result = True
            else:
                result = False
        except:
            result = True
        self.anglel = self.angle
        return result

    def recolor(self):
        try:
            if (
                self.parent.rcolor != self.rcolorl
                or self.parent.rcolor != self.parent.rcolorl
            ):
                result = True
            else:
                result = False
        except:
            result = True

        self.rcolorl = self.parent.rcolor
        return result

    def rescale(self):
        try:
            if self.scale != self.scalel:  # or self.angle != self.anglel:
                result = True
            else:
                result = False
        except:  # for first time
            result = True
        self.scalel = self.scale
        return result

    def __init__(self, limage=0, limage2=0):
        self.parent = self  # by default, so always a parent exists. ultimately means the parent of man is man
        super(A, self).__init__()  # call Sprite initializer
        self.image1, self.rect1 = load_image(limage, None)
        self.image, self.rect = self.image1, self.rect1
        # self.image_subpixel = SubPixelSurface(self.image)

        self.original1, self.rect1 = load_image(limage, None)
        self.original, self.rect = self.original1, self.rect1
        if not limage2 == 0:
            self.image2, self.rect2 = load_image(limage2, None)  # for hearts
            self.original2, self.rect2 = load_image(limage2, None)  # for hearts

        self.image3, self.rect3 = get_alphaed(self.image1, 100)
        self.original3, self.rect3 = get_alphaed(self.image1, 100)

        self.origwidth = self.rect.width
        self.origheight = self.rect.height
        self.scale = self.rect.width
        self.scalelast = 0  # so that it will do the first scale

        self.x = 0
        self.y = 0
        self.xvc = 0.0
        self.yvc = 0.0
        self.xv = 0.0  # x velocity supplied
        self.yv = 0.0
        self.xf = 0.0
        self.yf = 0

        self.angle = 0
        self.scaleincrement = 0.0

        self.t = 0.2  # time step
        self.mu = 0.1
        self.modifiedx = 0
        self.modifiedy = 0
        self.jumpcount = 0

        self.hashit = 1
        self.hashitt = 0
        self.hashitb = 0
        self.hashitl = 0
        self.hashitr = 0

        self.xvlast = 0
        self.yvlast = 0
        self.xflast = 0
        self.yflast = 0

        self.name = 0
        self.framecount = 100
        self.weregoing = 0
        self.pressingbutton3 = 0
        self.maxfrac = 10
        self.maxframe = 8

        self.fullstate = 1
        self.timesincelasthealth = 9000
        self.title = 0
        self.firingstate = 0
        self.timesinceupdate = 0
        self.explodecount = 1

        self.hashitlastt = 0
        self.hashitlastb = 0
        self.hashitlastl = 0
        self.hashitlastr = 0
        self.catchcount = 0
        self.modifiedscale = 0
        self.lasthealth = 1
        self.lastscale = 0
        self.score = 0

        self.init = Ob(0, 0)
        self.fixed = Ob(0, 0)
        self.best = Ob(0.0)

        self.random = random.random()
        self.hookhitcount = 0

        self.rcolor = 0
        self.bcolor = 0
        self.gcolor = 0

        self.rcolorl = 0
        self.bcolorl = 0
        self.gcolorl = 0

        self.explosive = 0
        self.hasflag = 0

        self.flagtaken = 0

        self.sound = Sound("sample.wav")
        try:
            self.sound.array = pygame.sndarray.array(self.sound.sound)
        except:
            print(
                "please install numeric for your version of python, a version for python 2.5 (windows) can be found on the pygame download page"
            )
        self.sound.parent = self

        # self.updated = 0
        self.flagbag = []

        self.tfirst = -1
        self.bfirst = -1
        self.lfirst = -1
        self.rfirst = -1
        self.lasttest = 0
        self.lasttest2 = 0
        self.listofblocks = []
        self.dealtwith = 0
        self.stopnow = 0
        self.werepoppin = 0
        self.oldlength = 0
        self.touching = 0

        self.best.x = 0
        self.best.y = 0
        self.targetfound = 0

        self.capturedlist = []
        self.captured = 0
        self.returned = 0

        try:
            self.target = game_state.man.init
        except:
            self.target = Ob()
        self.touchingcount = 0

        self.scroll = 0
        self.gunlist = []
        self.originallist = []
        self.state = 0
        self.lastscroll = 0
        self.on = 0
        self.onlast = 0
        self.blur = 0

    def update(self):  # man and otherss

        if self in game_state.home and not self in game_state.clones:
            for opponent in game_state.players:
                if opponent in game_state.grounds or opponent in game_state.bots:
                    if (
                        not opponent is self
                    ) and opponent.name != self.name:  # so bot  cant pick up network image of self
                        if opponent.flag.flagtaken == 0:  # grab a flag
                            if (
                                distance(opponent.flag, self)
                                < self.scale / 1 + opponent.flag.height() / 2
                            ):
                                self.flagbag.append(opponent.flag)
                                self.capturedlist.append(opponent.name)

            if (
                distance(self.init, self) < self.scale / 1 + self.flag.height() / 2
            ):  # bring it home
                if self.flag.x == self.init.x and self.flag.y == self.init.y:
                    self.captured = 1
                # if len(self.flagbag) != 0:
                # 	returnedflag.play(distance(self, focused))
            if distance(self, self.flag) < self.scale / 2:  # return your own flag
                if self.flag.x != self.init.x or self.flag.y != self.init.y:
                    if self.flag.flagtaken == 0:
                        self.returned = 1

        if self.title == "bullet":
            self.scale = self.parent.scale / 290 * 75
            self.scaledifference = 0
        self.scale *= game_state.masterscale

        self.lastscale = self.scale  # fixme, move to end of update?
        self.scale = self.scale * (100 + self.scaleincrement) / 100

        self.scaledifference = self.scale - self.lastscale

        # add forces together
        # variable forces already added in, so these must be adding not absolute!
        if self in game_state.home or self in game_state.clones:
            self.yf += -self.yvc * self.mu / 5  # /10   # friction, based on velocity
            if self.hashitlastb == 0:
                self.xf += -self.xvc * self.mu
            else:
                self.xf += (
                    -self.xvc * self.mu
                )  # more friction if you are running on the bottom#possible

        # calculate new velocity based on acceleration
        self.xvc += 2 * self.xf * self.t
        self.yvc += 2 * self.yf * self.t

        # apply non physical absolute velocties
        if self.modifiedx == 1:
            self.xvc = self.xv
        if self.modifiedy == 1:
            self.yvc = self.yv

        self.maxfrac = (
            int(max(math.fabs(self.xvc), math.fabs(self.yvc)) / 20) + 1
        )  # plus 1 to stop zero division#the faster you go, the more it will stop you going through walls. (can still go through really thin walls though)
        # print self.maxfrac

        game_state.hitter = self
        if (
            self is game_state.man
            or (self.title == "bullet" and self.hashit == 0)
            or self in game_state.bots
            or self in game_state.clones
        ):  # correct line
            # if self is man:
            ########
            for frac in range(0, self.maxfrac + 1):
                # is these isblack test come back true, no action taken, ie dont move the man
                if (
                    isblack(
                        *scrpos(
                            self.x
                            + self.scale / 2
                            + self.xvc * self.t * (frac / self.maxfrac),
                            self.y,
                        )
                    )
                    or isblack(
                        *scrpos(
                            self.x
                            + self.scale / 2
                            + self.xvc * self.t * (frac / self.maxfrac),
                            self.y - self.height() / (4.0),
                        )
                    )
                    or isblack(
                        *scrpos(
                            self.x
                            + self.scale / 2
                            + self.xvc * self.t * (frac / self.maxfrac),
                            self.y + self.height() / (4.0),
                        )
                    )
                ):
                    self.hashit = 1
                    self.hashitr = 1
                    if self.xvc >= 0:
                        self.xvc *= frac / self.maxfrac
                    break
            if self.xvc >= 0:  # so we dont end up moving twice
                self.x += self.xvc * self.t
            ########
            for frac in range(0, self.maxfrac + 1):
                if (
                    isblack(
                        *scrpos(
                            self.x
                            - self.scale / 2
                            + self.xvc * self.t * (frac / self.maxfrac),
                            self.y,
                        )
                    )
                    or isblack(
                        *scrpos(
                            self.x
                            - self.scale / 2
                            + self.xvc * self.t * (frac / self.maxfrac),
                            self.y - self.height() / (4.0),
                        )
                    )
                    or isblack(
                        *scrpos(
                            self.x
                            - self.scale / 2
                            + self.xvc * self.t * (frac / self.maxfrac),
                            self.y + self.height() / (4.0),
                        )
                    )
                ):
                    self.hashit = 1
                    self.hashitl = 1
                    if self.xvc <= 0:
                        self.xvc *= frac / self.maxfrac
                    break
            if self.xvc <= 0:
                self.x += self.xvc * self.t
            ########
            for frac in range(0, self.maxfrac + 1):
                if (
                    isblack(
                        *scrpos(
                            self.x,
                            self.y
                            + self.height() / 2
                            + self.yvc * (frac / self.maxfrac) * self.t,
                        )
                    )
                    or isblack(
                        *scrpos(
                            self.x - self.scale / (4.0),
                            self.y
                            + self.height() / 2
                            + self.yvc * (frac / self.maxfrac) * self.t,
                        )
                    )
                    or isblack(
                        *scrpos(
                            self.x + self.scale / (4.0),
                            self.y
                            + self.height() / 2
                            + self.yvc * (frac / self.maxfrac) * self.t,
                        )
                    )
                ):
                    self.hashit = 1
                    self.hashitb = 1
                    self.jumpcount = 0  # say it has
                    if self.yvc >= 0:
                        self.yvc *= frac / self.maxfrac  # slow it down
                    break
            if self.yvc >= 0:
                self.y += self.yvc * self.t
            #########
            for frac in range(0, self.maxfrac + 1):
                if (
                    isblack(
                        *scrpos(
                            self.x,
                            self.y
                            - self.height() / 2
                            + self.yvc * (frac / self.maxfrac) * self.t,
                        )
                    )
                    or isblack(
                        *scrpos(
                            self.x - self.scale / (4.0),
                            self.y
                            - self.height() / 2
                            + self.yvc * (frac / self.maxfrac) * self.t,
                        )
                    )
                    or isblack(
                        *scrpos(
                            self.x + self.scale / (4.0),
                            self.y
                            - self.height() / 2
                            + self.yvc * (frac / self.maxfrac) * self.t,
                        )
                    )
                ):
                    self.hashit = 1
                    self.hashitt = 1
                    # if self is bot:
                    # 	print "touchin top"
                    if self.yvc <= 0:
                        self.yvc *= frac / self.maxfrac
            if self.yvc <= 0:
                self.y += self.yvc * self.t

        else:
            self.x += self.xvc * self.t
            self.y += self.yvc * self.t

        if self.title == "bullet":
            if (
                self.hashit == 1
            ):  # ie if it is a bullet, which has hit an object, ie ignore complicated bit above, and override
                if self.explodecount == 0:
                    self.explode.play(distance(self, game_state.man))
                    self.explodecount = 1

                    if self.explosive == 1:
                        # need to abstract into setblack, for many backgrounds
                        utils.destroy(self.x, self.y, self)

                self.x = self.parent.x
                self.y = self.parent.y
                self.xvc = 0
                self.yvc = 0
            else:
                self.explodecount = 0

        # non phyiscal things
        if self.title == "bullet":  # ie if it is a bullet
            self.angle = math.pi + math.atan2(self.xvc, self.yvc)

        # this could be the thing blocking shooting when you are stuck between walls
        if self in game_state.home or self in game_state.clones:
            if (
                self.hashitb == 1 and self.hashitt == 1
            ):  # not perfect, it should check if expanding is going to make it collide, rather than whether t is colliding already
                if self.scaledifference > 0:
                    self.scale = self.lastscale
                    self.scaledifference = 0
            elif self.hashitl == 1 and self.hashitr == 1:
                if self.scaledifference > 0:
                    self.scale = self.lastscale
                    self.scaledifference = 0
            else:
                None

        if self.scaledifference > 0:  # so when you shrink, just shrinks to the center
            if self.hashitb == 1:
                if isblack(
                    *scrpos(
                        self.x,
                        self.y
                        - (self.scale + self.scaledifference)
                        * self.height()
                        / self.width()
                        / 2,
                    )
                ):  # odd code#shouldnt this just have self.scale, as difference is already added
                    None
                else:
                    self.y -= self.scaledifference * self.height() / (self.width() * 2)
            if self.hashitt == 1:
                if isblack(
                    *scrpos(
                        self.x,
                        self.y
                        + (self.scale + self.scaledifference)
                        * self.height()
                        / self.width()
                        / 2,
                    )
                ):
                    None
                else:
                    self.y += self.scaledifference * self.height() / (self.width() * 2)
            if self.hashitl == 1:
                if isblack(
                    *scrpos(self.x + (self.scale + self.scaledifference), self.y)
                ):
                    None
                else:
                    self.x += self.scaledifference / 2
            if self.hashitr == 1:
                if isblack(
                    *scrpos(self.x - (self.scale + self.scaledifference), self.y)
                ):
                    None
                else:
                    self.x -= self.scaledifference / 2

        if self is game_state.man:  # opponents dont use this routine :(
            self.squishsoundcount = 0
            if self.hashitt == 1 and self.hashitlastt == 0:
                self.squishsoundcount = 1
            if self.hashitb == 1 and self.hashitlastb == 0:
                self.squishsoundcount = 1
            if self.hashitl == 1 and self.hashitlastl == 0:
                self.squishsoundcount = 1
            if self.hashitr == 1 and self.hashitlastr == 0:
                self.squishsoundcount = 1
            if self.squishsoundcount == 1:
                game_state.hitwall.play(0)

        try:
            self.updatecolor()
        except:
            None

        if self.redraw() or game_state.whilecount <= 10:
            self.image = self.original

            if self in game_state.home and not self in game_state.clones:
                pygame.draw.circle(
                    self.image,
                    (self.rcolor, self.gcolor, self.bcolor),
                    (int(self.origwidth / 2), int(self.origheight / 2)),
                    int(self.origwidth * 0.4 + 1),
                    0,
                )  # could draw this circle onto a blank surface and then render that at subpixel places

            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )  # line seems redundant, but somehow isnt

            if self.title == "bullet":
                self.image2 = self.original2
                self.image2 = pygame.transform.scale(
                    self.image2, (int(self.scale), int(self.height()))
                )
                self.image2.fill(
                    (
                        255 - self.parent.rcolor,
                        255 - self.parent.gcolor,
                        255 - self.parent.bcolor,
                    ),
                    None,
                    BLEND_RGB_SUB,
                )
                self.image.blit(self.image2, (0, 0))
            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )
            self.image = pygame.transform.rotate(self.image, math.degrees(self.angle))

        self.rect = self.image.get_rect()
        self.rect.center = scrpos(self.x, self.y)

        self.hashitlastt = self.hashitt
        self.hashitlastb = self.hashitb
        self.hashitlastl = self.hashitl
        self.hashitlastr = self.hashitr

        self.xvlast = self.xvc
        self.yvlast = self.yvc
        self.xflast = self.xf
        self.yflast = self.yf

        # reset
        self.xv = 0
        self.yv = 0
        self.xf = 0
        self.yf = 0
        self.modifiedx = 0
        self.modifiedy = 0

        self.hashitt = 0
        self.hashitb = 0
        self.hashitl = 0
        self.hashitr = 0
        self.scale /= game_state.masterscale
