import pygame
from pygame.locals import BLEND_RGB_SUB

from game_state import input_state, world
from utils import real_pos, scr_pos

from .base import Base


class Cross(Base):
    def update(self) -> None:
        if self is world.man.cross:  # fixme, cross should stop being a sprite soon
            if self.parent.hook.firingstate == 0:
                self.pos.update(world.man.pos)
        if self.title == "cursor":
            self.pos.update(real_pos(input_state.mpx, input_state.mpy))
            self.scale = (
                input_state.focused.scale / 2
            )  # could cause problems with the two threads, due to setting scale somewhere in the middle....(mastersclae type problem)
        self.scale *= world.master_scale

        if self.redraw():
            self.image = self.original
            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )
            if self.title == "cursor":
                self.image.fill(
                    (
                        255 - input_state.focused.rcolor,
                        255 - input_state.focused.gcolor,
                        255 - input_state.focused.bcolor,
                    ),
                    None,
                    BLEND_RGB_SUB,
                )  # awesome, just changes the non transparent colors#

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos.x, self.pos.y)
        self.scale /= world.master_scale
