import math
from typing import Any

import pygame

import network
from display import display
from protocol import CURRENT, OWNER

from .transformable import Transformable


class Flag(Transformable):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._holder: Any = None
        self._flip_state = 1
        self._flag_taken = False

    def sync_from_server(
        self, flag_data: dict[str, Any], candidates: list[Any]
    ) -> None:
        owner = flag_data[OWNER]
        for candidate in candidates:
            if candidate.name == owner:
                self._holder = candidate
                self._flag_taken = True
                return
        self._holder = 0
        self.pos.update(flag_data[CURRENT][0], flag_data[CURRENT][1])
        self._flag_taken = False

    def update(self, dt: float = 0.0) -> None:

        if self._flag_taken:
            self.pos.x = self._holder.pos.x + self._holder.scale / 2 / 2
            self.pos.y = (
                self._holder.pos.y - self.height() / 2
            )  # should be different to line above
            self.scale = self._holder.scale
        else:
            self.scale = 30

    def render(self) -> None:
        if not network.is_server_connected():
            if self.image.get_size() != (0, 0):
                self.image = pygame.Surface((0, 0))
                self.rect = self.image.get_rect()
                self.invalidate_render_cache()
            return

        rescaled = self._rescale()
        recolored = self._recolor()

        tinted = self._get_tinted_original(recolored)

        if rescaled or recolored or not hasattr(self, "_image_straight"):
            self._image_straight = pygame.transform.scale(
                tinted, (int(self.scale), int(self.height()))
            )
            self.image = self._image_straight
            self._flip_state = 1

        if self._flag_taken:
            if math.pi < self._holder._gun._angle < 2 * math.pi:
                if self._flip_state == 1:
                    self.image = pygame.transform.flip(self._image_straight, 1, 0)
                    self._flip_state = 0
                self.pos.x -= self._holder.scale / 2
            else:
                if self._flip_state == 0:
                    self.image = self._image_straight
                    self._flip_state = 1

        self.rect = self.image.get_rect()
        self.rect.center = display.scr_pos(self.pos)
