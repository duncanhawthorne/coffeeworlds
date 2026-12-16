from __future__ import division, absolute_import, print_function
from six.moves import range
from six.moves import input

import os, pygame, math, time, sys, socket,select, six.moves._thread, colorsys, random
from pygame.locals import *
sys.path.append(os.path.split(sys.path[0])[0])
from Net import *
if not pygame.font: print('Warning, fonts disabled')
if not pygame.mixer: print('Warning, sound disabled')
from utils import *
import game_state
from ob import Ob
from sound import Sound
from a import A
from gun import Gun
from bullet import Bullet
from laser import Laser
from flame import Flame
from hook import Hook
from cross import Cross
from flag import Flag
from sound import *


class Man(A):
    def setMultiBullet(self, image):
        for i in range(0, 4):
            self.gunlist[0][1].append(Bullet(image))

            self.gunlist[0][1][i].image2, self.gunlist[0][1][i].rect2 = load_image(image[0:-4] + "variable.png", None)
            self.gunlist[0][1][i].original2, self.gunlist[0][1][i].rect2 = load_image(image[0:-4] + "variable.png",
                                                                                      None)
            self.gunlist[0][1][i].parent = self
            self.gunlist[0][1][i].explode = pistolhit
            self.gunlist[0][1][i].title = "bullet"

    def setBullet(self, image):
        self.b = Bullet(image)
        self.b.image2, self.b.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.b.original2, self.b.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.b.parent = self.parent
        self.b.title = "bullet"
        self.b.explode = explode

    def setLaser(self):
        self.laser0 = Laser("hook.png")
        self.laser0.parent = self.parent
        self.laser0.title = "bullet"
        self.laser1 = Laser("hook.png")
        self.laser1.parent = self.parent
        self.laser1.title = "bullet"

    def setFlame(self):
        self.flame = Flame("hook.png")
        self.flame.parent = self.parent
        self.flame.title = "bullet"

    def setGun0(self, image):

        self.gun0 = Gun(image)
        self.gun0.image2, self.gun0.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.gun0.original2, self.gun0.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.originallist.append(self.gun0.original2)

        self.gun0.parent = self
        self.gun0.title = "gun"

        self.gunlist.append([self.gun0, []])
        self.setMultiBullet("bullet0.png")

        self.gun0.gunnumber = 0

    def setGun1(self, image):

        self.gun1 = Gun(image)
        self.gun1.image2, self.gun1.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.gun1.original2, self.gun1.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.originallist.append(self.gun1.original2)

        self.gun1.parent = self
        self.gun1.title = "gun"

        self.gun1.setBullet("bullet1.png")

        self.gunlist.append([self.gun1, [self.gun1.b]])

        self.gun1.gunnumber = 1

    def setGun2(self, image):

        self.gun2 = Gun(image)
        self.gun2.image2, self.gun2.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.gun2.original2, self.gun2.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.originallist.append(self.gun2.original2)

        self.gun2.parent = self

        self.gun2.setLaser()
        self.gun2.laser0.lasercross = Ob()
        self.gun2.laser1.lasercross = Ob()

        self.gun2.laser0.lasercount = 0
        self.gun2.laser1.lasercount = 1

        self.gunlist.append([self.gun2, [self.gun2.laser0, self.gun2.laser1]])
        self.gun2.gunnumber = 2

    def setGun3(self, image):

        self.gun3 = Gun(image)
        self.gun3.image2, self.gun3.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.gun3.original2, self.gun3.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.originallist.append(self.gun3.original2)

        self.gun3.parent = self
        self.gun3.flamecross = Ob()

        self.gun3.setFlame()
        self.gun3.b = self.gun3.flame
        self.gun3.flame.weregoing = 0

        self.gunlist.append([self.gun3, [self.gun3.flame]])
        self.gun3.gunnumber = 3

    def setGun4(self, image):

        self.gun4 = Gun(image)
        self.gun4.image2, self.gun4.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.gun4.original2, self.gun4.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.originallist.append(self.gun4.original2)

        self.gun4.parent = self
        self.gun4.title = "gun"

        self.clone = Bot("mantransparent.png")
        self.clone.scale = 50
        self.clone.name = "clone"
        self.clone.clonecount = 0
        self.clone.parent = self

        self.gun4.clone = self.clone
        self.gun4.clone.setHook()
        self.gun4.clone.setCross()

        game_state.clones.append(self.gun4.clone)

        self.gunlist.append([self.gun4, [self.gun4.clone, self.gun4.clone.hook, self.gun4.clone.cross]])
        self.gun4.gunnumber = 4

    def setHook(self):
        self.hook = Hook("hook.png")
        self.hook.parent = self
        self.hook.title = "hook"

    def setCross(self):
        self.cross = Cross("cross.png")
        self.cross.parent = self
        self.cross.title = "cross"

    def setFlag(self, image):
        self.flag = Flag(image)
        self.flag.image2, self.flag.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.flag.original2, self.flag.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.flag.parent = self
        self.flag.title = "flag"

    def updatecolor(self):
        try:  # otherwise it is a race condition between the two threads
            self.colortmpcalc = self.position / numberofplayers * 0.8 + 0.2  ##scale 0.2 to 1
        except:
            if self in clone:
                self.colortmpcalc = 0  # black
            else:
                self.colortmpcalc = 1  # ie full color

        self.rcolor = colorsys.hsv_to_rgb(self.random, self.lasthealth, self.colortmpcalc)[0] * 255
        self.gcolor = colorsys.hsv_to_rgb(self.random, self.lasthealth, self.colortmpcalc)[1] * 255
        self.bcolor = colorsys.hsv_to_rgb(self.random, self.lasthealth, self.colortmpcalc)[2] * 255

        self.color = (self.rcolor, self.gcolor, self.bcolor)
