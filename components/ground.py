from __future__ import division, absolute_import, print_function

import pygame
from six.moves import input
from six.moves import range

from game_state import display, world
from utils import scr_pos
from .base import Base


class Ground(Base):
    def update(self):
        # blurring stuff
        if (
            self is world.front
        ):  # more general needed for more fronts#general fixme on thihs point#ie if self in fronts
            if display.blur == 2:
                if display.needs_mask == 0:
                    self.image = self.image3
            if display.blur == 0:
                if display.needs_mask == 0:
                    self.image = self.image1

        self.scale *= world.master_scale

        if (
            self.redraw()
        ):  # we dont want to have to redo scaling images for these big images everytime
            self.image1 = pygame.transform.scale(
                self.original1, (int(self.scale), int(self.height()))
            )
            self.image3 = pygame.transform.scale(
                self.original3, (int(self.scale), int(self.height()))
            )
            self.image = (
                self.image1
            )  # just the first time setup#should be done elsewhere fixme

            self.rect = (
                self.image.get_rect()
            )  # can be tabbed, as this only changes if the image changes, ie needs a redraw (FIXME, ie put me everywhere)
        self.rect.center = scr_pos(self.x, self.y)  #
        self.scale /= world.master_scale
