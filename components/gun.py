from __future__ import annotations

import math
from typing import Any

import pygame

from display import display
from input_handler import input_state
from sound import explode
from utils import Axis
from world import world

from .bullet import Bullet
from .flame import Flame
from .laser import Laser
from .transformable import Transformable


class Gun(Transformable):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._projectile: Any = None
        self._laser0: Laser | None = None
        self._laser1: Laser | None = None
        self._flame: Flame | None = None
        self._gun_number = 0
        self._scaled_cache: pygame.Surface | None = None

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

    def update(self, dt: float = 0.0) -> None:
        self._secondary_original = world.man._loadout.originals[
            self._gun_number % len(world.man._loadout.slots)
        ]  # hack

        self.scale = self.parent.scale * 1.5

        self.pos.update(self.parent.pos)

        if self.parent == world.man and input_state.focused == world.man:
            raw_angle = math.pi + math.atan2(
                input_state.mouse_pos.x - display.scr_pos_2(self.pos.x, Axis.X),
                input_state.mouse_pos.y - display.scr_pos_2(self.pos.y, Axis.Y),
            )
            self._angle = math.radians(round(math.degrees(raw_angle) / 2) * 2)

    def render(self) -> None:
        rescaled = self._rescale()
        recolored = self._recolor()
        reangled = self._reangle()

        tinted = self._get_tinted_original(recolored)

        if rescaled or recolored or self._scaled_cache is None:
            self._scaled_cache = pygame.transform.scale(
                tinted,
                (max(1, int(self.scale)), max(1, int(self.height()))),
            )

        if rescaled or recolored or reangled:
            if math.pi < self._angle < 2 * math.pi:
                base = self._scaled_cache
            else:
                base = pygame.transform.flip(self._scaled_cache, 1, 0)
            self.image = pygame.transform.rotate(base, math.degrees(self._angle))

        self.rect = self.image.get_rect()
        self.rect.center = display.scr_pos(self.pos)
