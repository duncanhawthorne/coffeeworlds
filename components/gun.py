from __future__ import division, absolute_import, print_function

import math

import pygame
from pygame.locals import BLEND_RGB_SUB
from six.moves import input
from six.moves import range

from game_state import input_state, world
from sound import explode
from utils import load_image, scr_pos, scr_pos_2
from .base import Base
from .bullet import Bullet
from .flame import Flame
from .laser import Laser


class Gun(Base):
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
        self.original2 = world.man.originallist[
            self.gunnumber % len(world.man.gunlist)
        ]  # hack

        self.scale = self.parent.scale * 1.5
        self.scale *= world.master_scale

        self.x = self.parent.x
        self.y = self.parent.y

        if self.parent == world.man and input_state.focused == world.man:
            self.angle = math.pi + math.atan2(
                input_state.mpx - scr_pos_2(self.x, "x"),
                input_state.mpy - scr_pos_2(self.y, "y"),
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
        self.rect.center = scr_pos(self.x, self.y)
        self.scale /= world.master_scale
