import pygame

import config
from game_state import display, wasm, world
from utils import scr_pos

from .base import Base


class Ground(Base):
    def update(self) -> None:
        # blurring stuff
        if (
            self is world.front
        ):  # more general needed for more fronts#general fixme on thihs point#ie if self in fronts
            if display.blur == 2:
                if not display.needs_mask and self.image3 is not None:
                    self.image = self.image3
            if display.blur == 0:
                if not display.needs_mask:
                    self.image = self.image1

        if self is world.back:
            # Keep world.back.rect synced during update() because is_black()
            # tests screen-space collisions against world.back.rect during physics.
            if self.redraw():
                self.rect = pygame.Rect(0, 0, int(self.scale), int(self.height()))
            self.rect.center = scr_pos(self.pos)

    def render(self) -> None:
        if self is world.back:
            return
        if (
            self.redraw()
        ):  # we dont want to have to redo scaling images for these big images everytime
            self.image1 = pygame.transform.scale(
                self.original1, (int(self.scale), int(self.height()))
            )
            if display.blurring and (not wasm or config.SHOULD_BLUR_ON_WASM):
                self.image3 = pygame.transform.scale(
                    self.original3, (int(self.scale), int(self.height()))
                )
            else:
                self.image3 = None
            self.image = (
                self.image1
            )  # just the first time setup#should be done elsewhere fixme

            self.rect = self.image.get_rect()  # can be tabbed, as this only changes if the image changes, ie needs a redraw (FIXME, ie put me everywhere)
        self.rect.center = scr_pos(self.pos)
