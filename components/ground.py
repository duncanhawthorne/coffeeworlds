from typing import Any

import pygame

import config
from game_state import display, wasm, world
from utils import make_alpha_surface, scr_pos

from .base import Base


class Ground(Base):
    def __init__(self, image_path: Any = 0, secondary_image_path: Any = None) -> None:
        super().__init__(image_path, secondary_image_path)
        self.image1 = self.image
        self._original3, _ = make_alpha_surface(self.image1, 100)
        self.image3: pygame.Surface | None = self._original3.copy()

    def update(self) -> None:
        # blurring stuff
        if (
            self is world.visual_map and not display.needs_mask
        ):  # more general needed for more fronts#general fixme on thihs point#ie if self in fronts
            if display.blur == display.BLUR_ACTIVE and self.image3 is not None:
                self.image = self.image3
            elif display.blur == display.BLUR_OFF:
                self.image = self.image1

        if self is world.collision_map:
            # Keep world.collision_map.rect synced during update() because is_black()
            # tests screen-space collisions against world.collision_map.rect during physics.
            if self._redraw():
                self.rect = pygame.Rect(0, 0, int(self.scale), int(self.height()))
            self.rect.center = scr_pos(self.pos)

    def render(self) -> None:
        if self is world.collision_map:
            return
        if (
            self._redraw()
        ):  # we dont want to have to redo scaling images for these big images everytime
            self.image1 = pygame.transform.scale(
                self.original, (int(self.scale), int(self.height()))
            )
            if display.blurring and (not wasm or config.SHOULD_BLUR_ON_WASM):
                self.image3 = pygame.transform.scale(
                    self._original3, (int(self.scale), int(self.height()))
                )
            else:
                self.image3 = None
            self.image = (
                self.image1
            )  # just the first time setup#should be done elsewhere fixme

            self.rect = self.image.get_rect()  # can be tabbed, as this only changes if the image changes, ie needs a redraw (FIXME, ie put me everywhere)
        self.rect.center = scr_pos(self.pos)
