import math
from typing import Any

import pygame

from protocol import CURRENT, OWNER
from utils import scr_pos

from .base import Base


class Flag(Base):
    def __init__(self, image_path: Any = 0, secondary_image_path: Any = None) -> None:
        super().__init__(image_path, secondary_image_path)
        self.holder: Any = None
        self._flip_state = 1
        self.flag_taken = False

    def sync_from_server(
        self, flag_data: dict[str, Any], candidates: list[Any]
    ) -> None:
        owner = flag_data[OWNER]
        for candidate in candidates:
            if candidate.name == owner:
                self.holder = candidate
                self.flag_taken = True
                return
        self.holder = 0
        self.pos.update(flag_data[CURRENT][0], flag_data[CURRENT][1])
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

    def render(self) -> None:
        rescaled = self._rescale()
        recolored = self._recolor()

        tinted = self._get_tinted_original(recolored)

        if rescaled or recolored or not hasattr(self, "_image_straight"):
            self._image_straight = pygame.transform.scale(
                tinted, (int(self.scale), int(self.height()))
            )
            self.image = self._image_straight
            self._flip_state = 1

        if self.flag_taken:
            if math.pi < self.holder.gun.angle < 2 * math.pi:
                if self._flip_state == 1:
                    self.image = pygame.transform.flip(self._image_straight, 1, 0)
                    self._flip_state = 0
                self.pos.x -= self.holder.scale / 2
            else:
                if self._flip_state == 0:
                    self.image = self._image_straight
                    self._flip_state = 1

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos)
