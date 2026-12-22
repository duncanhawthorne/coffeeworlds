import math
import sys
from typing import Any

import pygame
from pygame.locals import BLEND_RGB_SUB

from game_state import world
from utils import scr_pos

from .base import Base


class Flag(Base):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.holder: Any = None
        self.flipstate = 1
        self.flagtaken = False

    def update(self) -> None:

        if self.flagtaken:
            self.pos.x = self.holder.pos.x + self.holder.scale / 2 / 2
            self.pos.y = (
                self.holder.pos.y - self.height() / 2
            )  # should be different to line above
            self.scale = self.holder.scale
        else:
            self.scale = 30

        rescaled = self.rescale()
        recolored = self.recolor()

        if recolored or not hasattr(self, "_tinted_original"):
            tinted = self.original.copy()
            self.image2 = self.original2.copy()

            try:
                self.image2.fill(
                    self.parent.color.invert(),
                    None,
                    BLEND_RGB_SUB,
                )
            except pygame.error:
                print("requires pygame 1.8.1")
                sys.exit()  # fixme, put this back in

            tinted.blit(self.image2, (0, 0))
            self._tinted_original = tinted

        if rescaled or recolored or not hasattr(self, "imagestraight"):
            self.imagestraight = pygame.transform.scale(
                self._tinted_original, (int(self.scale), int(self.height()))
            )
            self.image = self.imagestraight
            self.flipstate = 1

        if self.flagtaken:
            if math.pi < self.holder.gun.angle < 2 * math.pi:
                if self.flipstate == 1:
                    self.image = pygame.transform.flip(self.imagestraight, 1, 0)
                    self.flipstate = 0
                try:
                    self.pos.x -= self.holder.scale / 2
                except AttributeError:  # must be held by no one
                    pass
            else:
                if self.flipstate == 0:
                    self.image = self.imagestraight
                    self.flipstate = 1

        self.scale *= world.master_scale

        self.scalelast = self.scale

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos)
        self.scale /= world.master_scale
