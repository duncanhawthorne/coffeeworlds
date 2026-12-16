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
import game_state

sys.path.append(os.path.split(sys.path[0])[0])

if not pygame.font:
    print("Warning, fonts disabled")
if not pygame.mixer:
    print("Warning, sound disabled")
from utils import *

memory = {}


def last(
    arg,
):  # not used currently#my idea to replace test comparing current value of a variable to its value the last time it was checked
    # result = []
    found = 0
    for item in globals():
        if (
            globals()[item] is arg
        ):  # thank you python, for being awesome. now vaiables know their own names
            # print item
            if item in memory:
                bob = memory[item]
                memory[item] = globals()[item]
                return bob  # ie return old value
            else:
                memory[item] = globals()[item]
    if found == 0:
        return "wasnt in list"

    # if globals()[item] == memory[item]
    #    return True
    # else:
    #    return False
    # result.append(item)


# None


def connect():
    client_server_sock = socket.socket()
    try:
        client_server_sock.connect(("localhost", 6317))
    except OSError:
        client_server_sock.close()
        raise
    return client_server_sock


def related(a, b):
    try:
        if a is b or a is b.parent or b is a.parent:
            return True
    except AttributeError:
        pass

    try:
        if a.name == b.name and a.name != 0:
            return True
    except AttributeError:
        pass

    try:
        if b.parent.name == a.name:
            return True
    except AttributeError:
        pass

    return b in game_state.bots and a in game_state.players


def distance(p1, p2):
    total = 0
    for i in range(len(p1)):
        total += (p1[i] - p2[i]) ** 2
    return total ** (1 / 2)


# distance2(p1[0], p1[1], p2[0], p2[1])


def distance2(a, b, c, d):
    return math.sqrt((a - c) * (a - c) + (b - d) * (b - d))


def findangle(q, w, e, r):  # angle a to b
    return math.pi + math.atan2((q - e), (w - r))


def order(a, list):  #
    score = -1  # as it is going to match itself
    for i in range(len(list)):
        if a <= list[i]:  # note < on its own gives tradition positions
            score += 1
    return score


def load_image(name, colorkey=None):
    fullname = os.path.join("data", name)
    image = pygame.image.load(fullname)
    image = image.convert_alpha()
    return image, image.get_rect()


def load_sound(name):
    fullname = os.path.join("data", name)
    sound = pygame.mixer.Sound(fullname)
    return sound


def scrpos2(value, coord):
    area = pygame.display.get_surface().get_rect()
    if coord == "x":
        # this causes a problem i havent been able to work through due to circularity of ideas. means you can move the mouse and move the guy#done
        tmpdist = (
            game_state.mpx - game_state.gunformotiontracking.xrectfixed
        ) / 4  # so it moves with the mouse
        # tmpdist = (mpx - man.x)/4
        newpos = game_state.focused.fixed.x + tmpdist
        if (
            -(newpos - game_state.back.rect.width / 2) <= area.width / 2
        ):  # so it is block from going off the map
            centerx = game_state.back.rect.width / 2 - area.width / 2
        elif newpos - (-game_state.back.rect.width / 2) <= area.width / 2:
            centerx = (-game_state.back.rect.width / 2) + area.width / 2
        else:
            centerx = newpos
        returnvalue = (
            ((value - centerx) * game_state.masterscale + centerx) - centerx
        ) + area.width / 2
        return returnvalue
    else:
        tmpdist = (game_state.mpy - game_state.gunformotiontracking.yrectfixed) / 4
        # tmpdist = (mpy - man.y)/4
        newpos = game_state.focused.fixed.y + tmpdist
        if -(newpos - game_state.back.rect.height / 2) <= area.height / 2:
            centery = game_state.back.rect.height / 2 - area.height / 2
        elif newpos - (-game_state.back.rect.height / 2) <= area.height / 2:
            centery = (-game_state.back.rect.height / 2) + area.height / 2
        else:
            centery = newpos
        return (
            ((value - centery) * game_state.masterscale + centery) - centery
        ) + area.height / 2


def realpos2(value, coord):
    area = pygame.display.get_surface().get_rect()
    if coord == "x":
        # tmpdist = 0
        tmpdist = (game_state.mpx - game_state.gunformotiontracking.xrectfixed) / 4
        # tmpdist = (mpx - man.x)/4
        newpos = game_state.focused.fixed.x + tmpdist
        if -(newpos - game_state.back.rect.width / 2) <= area.width / 2:
            centerx = game_state.back.rect.width / 2 - area.width / 2
        elif newpos - (-game_state.back.rect.width / 2) <= area.width / 2:
            centerx = (-game_state.back.rect.width / 2) + area.width / 2
        else:
            centerx = newpos
        return (
            (
                (value - scrpos2(centerx, "x")) / game_state.masterscale
                + scrpos2(centerx, "x")
            )
            + centerx
        ) - area.width / 2
    else:
        # tmpdist = 0
        tmpdist = (game_state.mpy - game_state.gunformotiontracking.yrectfixed) / 4
        # tmpdist = (mpy - man.y)/4
        newpos = game_state.focused.fixed.y + tmpdist
        if -(newpos - game_state.back.rect.height / 2) <= area.height / 2:
            centery = game_state.back.rect.height / 2 - area.height / 2
        elif newpos - (-game_state.back.rect.height / 2) <= area.height / 2:
            centery = (-game_state.back.rect.height / 2) + area.height / 2
        else:
            centery = newpos
        return (
            (
                (value - scrpos2(centery, "y")) / game_state.masterscale
                + scrpos2(centery, "y")
            )
            + centery
        ) - area.height / 2


def scrpos(value0, value1):
    return scrpos2(value0, "x"), scrpos2(value1, "y")


def realpos(value0, value1):
    return realpos2(value0, "x"), realpos2(value1, "y")


def findempty(front):
    random.seed()
    count = 0
    foundstart = False
    game_state.hitter = 0
    x, y = 0, 0
    while not foundstart:
        count += 1
        x = random.randint(int(-front.scale / 2), int(front.scale / 2))
        y = random.randint(
            int(-front.height() / 2), int(front.scale / front.height() / 2)
        )
        foundstart = True
        for i in range(-18, 18):
            for j in range(-18, 18):
                if isblack(*scrpos(x + i, y + j)):
                    foundstart = False
                    break
    return x, y


def debugdraw(a, b):
    pygame.draw.circle(
        game_state.front.image,
        (0, 0, 0),
        (int(a + game_state.front.scale / 2), int(b + game_state.front.height())),
        2,
        0,
    )


def get_alphaed(surf, alpha):  # thanks claudio canepa
    global tmpsurf
    try:
        if game_state.front.scale != game_state.front.scalelast or 1 == 1:
            tmpsurf = pygame.transform.scale(
                tmpsurf, (int(surf.scale), int(surf.height()))
            )
        print("sucessful try")
    # if tmpsurf.hopingforacrash == 1:
    #    None
    except:
        tmpsurf = pygame.Surface(surf.get_size(), SRCALPHA, 32)
    tmpsurf.fill((255, 255, 255, alpha))
    # tmpsurf.blit( surf, (0,0), None, BLEND_RGB_SUB)
    # BLEND_RGB_SUB
    tmpsurf.blit(surf, (0, 0), None, BLEND_RGBA_MULT)
    return tmpsurf, tmpsurf.get_rect()


def collidepoint(self):
    if self.hashitlastt == 1:
        self.lasttest = "t"
        return self.x, self.y - self.scale / 2
    if self.hashitlastb == 1:
        self.lasttest = "b"
        return self.x, self.y + self.scale / 2
    if self.hashitlastl == 1:
        self.lasttest = "l"
        return self.x - self.height() / 2, self.y
    if self.hashitlastr == 1:
        self.lasttest = "r"
        return self.x + self.height() / 2, self.y

    if self.lasttest == "t":
        return self.x, self.y - self.scale / 2
    if self.lasttest == "b":
        return self.x, self.y + self.scale / 2
    if self.lasttest == "l":
        return self.x - self.height() / 2, self.y
    if self.lasttest == "r":
        return self.x + self.height() / 2, self.y


# anticlockwise = 1
def findnext(self):
    found = False
    tmpangle = math.pi + findangle(self.x, self.y, *collidepoint(self))
    count = 1
    circlefrac = 1 / 32
    a, b = self.x, self.y
    while not found:
        if self.anticlockwise == 1:
            tmpangle += 2 * math.pi * circlefrac
        else:
            tmpangle -= 2 * math.pi * circlefrac
        a, b = collidepoint(self)[0] + count * self.scale * math.sin(
            tmpangle
        ), collidepoint(self)[1] + count * self.scale * math.cos(
            tmpangle
        )  # fixme, needs origwidth trciks
        game_state.hitter = self
        if isblack(*scrpos(a, b)):
            found = True
        count += circlefrac / 8

    if self.anticlockwise == 1:
        if self.lasttest == "t" and self.hashitlastr == 0:
            return a + 1 * self.scale, b
        if self.lasttest == "b" and self.hashitlastl == 0:
            return a - 1 * self.scale, b
        if self.lasttest == "l" and self.hashitlastt == 0:
            return a, b - 1 * self.scale
        if self.lasttest == "r" and self.hashitlastb == 0:
            return a, b + 1 * self.scale  # fixme origwidth
    else:
        if self.lasttest == "t" and self.hashitlastl == 0:
            return a - 1 * self.scale, b
        if self.lasttest == "b" and self.hashitlastr == 0:
            return a + 1 * self.scale, b
        if self.lasttest == "l" and self.hashitlastb == 0:
            return a, b + 1 * self.scale
        if self.lasttest == "r" and self.hashitlastt == 0:
            return a, b - 1 * self.scale  # fixme origwidth

    if self.anticlockwise == 1:
        if self.lasttest == "t" and self.hashitlastr == 1:
            return a, b + 1 * self.scale
        if self.lasttest == "b" and self.hashitlastl == 1:
            return a, b - 1 * self.scale
        if self.lasttest == "l" and self.hashitlastt == 1:
            return a + 1 * self.scale, b
        if self.lasttest == "r" and self.hashitlastb == 1:
            return (a - 1 * self.scale,)
    else:
        if self.lasttest == "t" and self.hashitlastl == 1:
            return a, b + 1 * self.scale
        if self.lasttest == "b" and self.hashitlastr == 1:
            return a, b - 1 * self.scale
        if self.lasttest == "l" and self.hashitlastb == 1:
            return a + 1 * self.scale, b
        if self.lasttest == "r" and self.hashitlastt == 1:
            return a - 1 * self.scale, b

    return a, b


def chooseclock(self):
    plus = getattr(self, "anticlockwise", 0)
    if self.hashitlastt == 1:
        if self.xv >= 0:
            plus = 1
        else:
            plus = 0
    if self.hashitlastb == 1:
        if self.xv >= 0:
            plus = 0
        else:
            plus = 1
    if self.hashitlastl == 1:
        if self.yv >= 0:
            plus = 0
        else:
            plus = 1
    if self.hashitlastr == 1:
        if self.yv >= 0:
            plus = 1
        else:
            plus = 0
    self.anticlockwise = plus


def isblack(x, y):
    try:
        if (
            game_state.hitter.title == "bullet"
            and game_state.hitter.parent in game_state.home
        ):  # local players bullets
            firing = 1
        else:
            firing = 0
    except AttributeError:
        firing = 0

    by = game_state.hitter

    x = int(x)
    y = int(y)
    (rx, ry) = realpos(x, y)  # needs top left to be at 0,0 to work
    for item in game_state.grounds:
        if not related(item, by):
            # fixme, for speed, should only do perpixel test on back in grounds, for everything else, just do rectcollide test
            if item.rect.collidepoint(
                x, y
            ):  # makes sure that the later pixel test is really on the image
                (imagex, imagey) = (
                    int(
                        (item.origwidth / item.width())
                        * (rx - realpos2(item.rect.left, "x"))
                    ),
                    int(
                        (item.origheight / item.height())
                        * (ry - realpos2(item.rect.top, "y"))
                    ),
                )  # gets coords on image, relative to image

                try:  # i cant work out why, but sometimes the rect.collidepoint test doesnt give me what i expect so i still put this inside a try test
                    # if not item.image.get_at((imagex , imagey)) == (255, 255, 255, 255): #the test to use if no array but just want to test image
                    # if item.array[int(imagex)][int(imagey)] != 0:
                    if item.array[int(imagex)][int(imagey)] != 16777215:  # isnt white
                        # if not item.array[int(imagex)][int(imagey)] == [255, 255, 255]:
                        if firing == 1:
                            if (
                                item in game_state.opponents
                                or item is game_state.man
                                or item in game_state.bots
                            ):  # stuff abut the shooting switch
                                if (
                                    not [item, game_state.hitter.parent]
                                    in game_state.listofdeaths
                                ):  # only add new deaths.
                                    game_state.listofdeaths.append(
                                        [item, game_state.hitter.parent]
                                    )  # not really appropriate place in a test for an action to take place#needs parent as it is a bullet
                        game_state.isblackobject = item
                        return True  # first true deserves a return
                except:
                    return False
    return False  # if youve got through it all without a return


def destroy(x, y, self):
    for item in game_state.grounds:
        if (
            not item in game_state.opponents
            and not item is game_state.man
            and not item in game_state.bots
        ):
            (imagex, imagey) = (
                int(
                    (item.origwidth / item.width())
                    * (x - realpos2(item.rect.left, "x"))
                ),
                int(
                    (item.origheight / item.height())
                    * (y - realpos2(item.rect.top, "y"))
                ),
            )

            # valuesdone = []#this method you stop hashing lines#make it global if you want it to be perfect, but it is slow
            for i in range(
                int(imagex - 7 * self.parent.scale / 30),
                int(imagex + 7 * self.parent.scale / 30),
            ):
                for j in range(
                    int(imagey - 7 * self.parent.scale / 30),
                    int(imagey + 7 * self.parent.scale / 30),
                ):
                    try:
                        if (
                            distance2(imagex, imagey, i, j)
                            <= 7 * self.parent.scale / 30
                        ):
                            if item.array[i][j] != 16777215:
                                item.array[i][j] = 16777215
                                for k in range(
                                    int(-(item.front.width() / item.origwidth) / 2),
                                    int((item.front.width() / item.origwidth) / 2),
                                ):
                                    for l in range(
                                        int(
                                            -(item.front.height() / item.origheight / 2)
                                        ),
                                        int(item.front.height() / item.origheight / 2),
                                    ):
                                        for imageq in [
                                            item.front.image1,
                                            item.front.image3,
                                        ]:
                                            if (
                                                imageq == item.front.image3
                                                and not blurring
                                            ):  # image3 being the blur layer
                                                pass  # little hacky to speed up when not blurring
                                            else:
                                                imageq.lock()
                                                try:
                                                    y = (
                                                        i
                                                        * item.front.width()
                                                        / item.origwidth
                                                        + k
                                                    )
                                                    z = (
                                                        j
                                                        * item.front.height()
                                                        / item.origheight
                                                        + l
                                                    )
                                                    r, g, b, a = imageq.get_at(
                                                        (int(y), int(z))
                                                    )
                                                    imageq.set_at(
                                                        (int(y), int(z)),
                                                        (r / 1.5, g / 1.5, b / 1.5),
                                                    )  # make darker is
                                                except:
                                                    pass
                                                imageq.unlock()
                    except:
                        pass
