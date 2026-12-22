from __future__ import annotations

import math
from typing import Any

import pygame
from pygame import Vector2

from game_state import input_state, world
from sound import explode
from utils import scr_pos, scr_pos_2

from .base import Base
from .bullet import Bullet
from .flame import Flame
from .laser import Laser


class Gun(Base):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.projectile: Any = None
        self.laser0: Laser | None = None
        self.laser1: Laser | None = None
        self.flame: Flame | None = None
        self.flame_cross = Vector2(0, 0)
        self.clone: Any = None
        self.gun_number = 0
        self.rect_fixed = Vector2(0, 0)

    def set_bullet(self, image: str) -> None:
        self.projectile = Bullet(image, image[:-4] + "variable.png")
        self.projectile.parent = self.parent
        self.projectile.explode = explode

    def set_laser(self) -> None:
        self.laser0 = Laser("hook.png")
        self.laser0.parent = self.parent
        self.laser1 = Laser("hook.png")
        self.laser1.parent = self.parent

    def set_flame(self) -> None:
        self.flame = Flame("hook.png")
        self.flame.parent = self.parent

    def snapshot_camera_anchor(self) -> None:
        if self is input_state.gun_for_motion_tracking:
            self.rect_fixed = Vector2(self.rect.center)

    def update(self) -> None:
        self.original2 = world.man.original_list[
            self.gun_number % len(world.man.gun_list)
        ]  # hack

        self.scale = self.parent.scale * 1.5

        self.pos.update(self.parent.pos)

        if self.parent == world.man and input_state.focused == world.man:
            self.angle = math.pi + math.atan2(
                input_state.mouse_pos.x - scr_pos_2(self.pos.x, "x"),
                input_state.mouse_pos.y - scr_pos_2(self.pos.y, "y"),
            )

        if self is input_state.gun_for_motion_tracking:
            self.rect.center = scr_pos(self.pos)

    def render(self) -> None:
        rescaled = self.rescale()
        recolored = self.recolor()
        reangled = self.reangle()

        tinted = self._get_tinted_original(recolored)

        if rescaled or recolored or reangled:
            if math.pi < self.angle < 2 * math.pi:
                base = tinted
            else:
                base = pygame.transform.flip(tinted, 1, 0)
            rotated = pygame.transform.rotate(base, math.degrees(self.angle))
            scale_ratio = self.scale / self.orig_size.x
            self.image = pygame.transform.scale(
                rotated,
                (
                    max(1, int(rotated.get_width() * scale_ratio)),
                    max(1, int(rotated.get_height() * scale_ratio)),
                ),
            )

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos)
