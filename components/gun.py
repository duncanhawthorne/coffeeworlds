import math

import pygame
from pygame.locals import BLEND_RGB_SUB

from game_state import input_state, world
from sound import explode
from utils import load_image, scr_pos, scr_pos_2

from .base import Base
from .bullet import Bullet
from .flame import Flame
from .laser import Laser


class Gun(Base):
    def set_bullet(self, image: str) -> None:
        self.b = Bullet(image)
        self.b.image2, self.b.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.b.original2, self.b.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.b.parent = self.parent
        self.b.title = "bullet"
        self.b.explode = explode

    def set_laser(self) -> None:
        self.laser0 = Laser("hook.png")
        self.laser0.parent = self.parent
        self.laser0.title = "bullet"
        self.laser1 = Laser("hook.png")
        self.laser1.parent = self.parent
        self.laser1.title = "bullet"

    def set_flame(self) -> None:
        self.flame = Flame("hook.png")
        self.flame.parent = self.parent
        self.flame.title = "bullet"

    def update(self) -> None:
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

        rescaled = self.rescale()
        recolored = self.recolor()
        reangled = self.reangle()

        if recolored or not hasattr(self, "_tinted_original"):
            tinted = self.original.copy()

            # remove this to turn off gun coloring
            self.image2 = self.original2.copy()
            self.image2.fill(
                (
                    255 - self.parent.rcolor,
                    255 - self.parent.gcolor,
                    255 - self.parent.bcolor,
                ),
                None,
                BLEND_RGB_SUB,
            )
            tinted.blit(self.image2, (0, 0))
            self._tinted_original = tinted

        if rescaled or recolored or reangled:
            if math.pi < self.angle < 2 * math.pi:
                base = self._tinted_original
            else:
                base = pygame.transform.flip(self._tinted_original, 1, 0)
            rotated = pygame.transform.rotate(base, math.degrees(self.angle))
            scale_ratio = self.scale / self.origwidth
            self.image = pygame.transform.scale(
                rotated,
                (
                    max(1, int(rotated.get_width() * scale_ratio)),
                    max(1, int(rotated.get_height() * scale_ratio)),
                ),
            )

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.x, self.y)
        self.scale /= world.master_scale
