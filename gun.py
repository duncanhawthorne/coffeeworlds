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
from bullet import Bullet
from laser import Laser
from flame import Flame
from sound import *


class Gun(A):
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

    def update(self):
        self.original2 = game_state.man.originallist[
            self.gunnumber % len(game_state.man.gunlist)
        ]  # hack

        self.scale = self.parent.scale * 1.5
        self.scale *= game_state.masterscale

        self.x = self.parent.x
        self.y = self.parent.y

        if self.parent == game_state.man and game_state.focused == game_state.man:
            self.angle = math.pi + math.atan2(
                game_state.mpx - scrpos2(self.x, "x"),
                game_state.mpy - scrpos2(self.y, "y"),
            )

        if self.rescale() or self.recolor():  # or True:
            self.image = self.original

            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )

            # remove this to turn off gun coloring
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
            self.imagestraight = self.image
        # else:
        if math.pi < self.angle < 2 * math.pi:
            self.image = self.imagestraight
        else:
            self.image = self.imagestraight
            self.image = pygame.transform.flip(self.image, 1, 0)
        self.image = pygame.transform.rotate(self.image, math.degrees(self.angle))

        self.rect = self.image.get_rect()
        self.rect.center = scrpos(self.x, self.y)
        self.scale /= game_state.masterscale
