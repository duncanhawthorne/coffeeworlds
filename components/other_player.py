from __future__ import division, absolute_import, print_function

import pygame
from six.moves import input
from six.moves import range

from game_state import world
from utils import scr_pos
from .man import Man


class OtherPlayer(Man):
    def update(self):
        self.scale *= (
            world.master_scale
        )  # could cause problems with the two threads, due to setting scale somewhere in the middle....

        self.updatecolor()

        if self.redraw():
            self.image = self.original
            try:
                pygame.draw.circle(
                    self.image,
                    (self.rcolor, self.gcolor, self.bcolor),
                    (int(self.origwidth / 2), int(self.origheight / 2)),
                    int(self.origwidth * 0.4 + 1),
                    0,
                )
            except:
                pass
            # dont understnad why this is needed
            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )  # sadly locks everyhting to being squares

        if self.timesinceupdate != 0:  # incase the server is slow
            self.x += self.xv * self.t
            self.y += self.yv * self.t
        self.timesinceupdate += 1
        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.x, self.y)  #
        self.scale /= world.master_scale
