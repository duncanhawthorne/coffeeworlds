import pygame

from game_state import world
from utils import scr_pos

from .man import Man


class OtherPlayer(Man):
    def update(self) -> None:
        self.scale *= world.master_scale  # could cause problems with the two threads, due to setting scale somewhere in the middle....

        self.updatecolor()

        if self.time_since_update != 0:  # incase the server is slow
            self.pos += self.v * self.t
        self.time_since_update += 1

        self.render()
        self.scale /= world.master_scale

    def render(self) -> None:
        if self.redraw():
            self.image = self.original
            try:
                pygame.draw.circle(
                    self.image,
                    self.color,
                    (int(self.orig_size.x / 2), int(self.orig_size.y / 2)),
                    int(self.orig_size.x * 0.4 + 1),
                    0,
                )
            except (AttributeError, TypeError):
                pass
            # dont understnad why this is needed
            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )  # sadly locks everyhting to being squares

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos)
