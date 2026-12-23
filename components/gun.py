from __future__ import annotations

import math
from typing import Any

import pygame
from pygame import Vector2

from display import display
from input_handler import input_state
from world import world
from sound import explode

from .base import Base
from .bullet import Bullet
from .flame import Flame
from .laser import Laser


class Gun(Base):
    def __init__(
        self, image_path: str | int = 0, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._projectile: Any = None
        self._laser0: Laser | None = None
        self._laser1: Laser | None = None
        self._flame: Flame | None = None
        self._gun_number = 0

    def set_bullet(self, image: str) -> None:
        self._projectile = Bullet(image, image[:-4] + "variable.png")
        self._projectile.parent = self.parent
        self._projectile._explode = explode

    def set_laser(self) -> None:
        self._laser0 = Laser("hook.png")
        self._laser0.parent = self.parent
        self._laser1 = Laser("hook.png")
        self._laser1.parent = self.parent

    def set_flame(self) -> None:
        self._flame = Flame("hook.png")
        self._flame.parent = self.parent

    def update(self) -> None:
        self._secondary_original = world.man._loadout.originals[
            self._gun_number % len(world.man._loadout.slots)
        ]  # hack

        self.scale = self.parent.scale * 1.5

        self.pos.update(self.parent.pos)

        if self.parent == world.man and input_state.focused == world.man:
            raw_angle = math.pi + math.atan2(
                input_state.mouse_pos.x - display.scr_pos_2(self.pos.x, "x"),
                input_state.mouse_pos.y - display.scr_pos_2(self.pos.y, "y"),
            )
            self._angle = math.radians(round(math.degrees(raw_angle) / 2) * 2)

    def render(self) -> None:
        rescaled = self._rescale()
        recolored = self._recolor()
        reangled = self._reangle()

        tinted = self._get_tinted_original(recolored)

        if rescaled or recolored or reangled:
            if math.pi < self._angle < 2 * math.pi:
                base = tinted
            else:
                base = pygame.transform.flip(tinted, 1, 0)
            rotated = pygame.transform.rotate(base, math.degrees(self._angle))
            scale_ratio = self.scale / self.orig_size.x
            self.image = pygame.transform.scale(
                rotated,
                (
                    max(1, int(rotated.get_width() * scale_ratio)),
                    max(1, int(rotated.get_height() * scale_ratio)),
                ),
            )

        self.rect = self.image.get_rect()
        self.rect.center = display.scr_pos(self.pos)
