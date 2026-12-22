import math
import sys
from typing import Any

import pygame

from game_state import world
from utils import scr_pos

from .base import Base


class Flag(Base):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.holder: Any = None
        self._flip_state = 1
        self.flag_taken = False

    def update(self) -> None:

        if self.flag_taken:
            self.pos.x = self.holder.pos.x + self.holder.scale / 2 / 2
            self.pos.y = (
                self.holder.pos.y - self.height() / 2
            )  # should be different to line above
            self.scale = self.holder.scale
        else:
            self.scale = 30

        self.render()

    def render(self) -> None:
        rescaled = self.rescale()
        recolored = self.recolor()

        if recolored or not hasattr(self, "_tinted_original"):
            try:
                self._tinted_original = self._make_tinted_surface()
            except pygame.error:
                print("requires pygame 1.8.1")
                sys.exit()  # fixme, put this back in

        if rescaled or recolored or not hasattr(self, "imagestraight"):
            self._image_straight = pygame.transform.scale(
                self._tinted_original, (int(self.scale), int(self.height()))
            )
            self.image = self._image_straight
            self._flip_state = 1

        if self.flag_taken:
            if math.pi < self.holder.gun.angle < 2 * math.pi:
                if self._flip_state == 1:
                    self.image = pygame.transform.flip(self._image_straight, 1, 0)
                    self._flip_state = 0
                try:
                    self.pos.x -= self.holder.scale / 2
                except AttributeError:  # must be held by no one
                    pass
            else:
                if self._flip_state == 0:
                    self.image = self._image_straight
                    self._flip_state = 1

        self.scale *= world.master_scale

        self.scale_last = self.scale

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos)
        self.scale /= world.master_scale
