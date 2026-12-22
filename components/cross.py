from typing import Any

import pygame
from pygame import Vector2
from pygame.locals import BLEND_RGB_SUB

from game_state import input_state, world
from utils import real_pos, scr_pos

from .base import Base


class Cross(Base):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.relative = Vector2(0, 0)
        self.hooked_object: Any = None

    def update(self) -> None:
        if self is world.man.cross:  # fixme, cross should stop being a sprite soon
            if not self.parent.hook.firing_state:
                self.pos.update(world.man.pos)
        if self is world.cursor:
            self.pos.update(real_pos(input_state.mouse_pos))
            self.scale = (
                input_state.focused.scale / 2
            )  # could cause problems with the two threads, due to setting scale somewhere in the middle....(mastersclae type problem)
        self.scale *= world.master_scale
        self.render()
        self.scale /= world.master_scale

    def render(self) -> None:
        if self.redraw():
            self.image = self.original
            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )
            if self is world.cursor:
                self.image.fill(
                    input_state.focused.color.invert(),
                    None,
                    BLEND_RGB_SUB,
                )  # awesome, just changes the non transparent colors#

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos)
