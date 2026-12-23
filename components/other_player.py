import pygame
from typing import Any

from .man import Man


class OtherPlayer(Man):
    def __init__(self, image_path: Any = 0, secondary_image_path: Any = None) -> None:
        super().__init__(image_path, secondary_image_path)
        self.time_since_update = 0
        self.last_scroll = 0

    def update(self) -> None:
        """Overrides Base.update(): skips local physics/collision and extrapolates from network velocity."""
        self._update_color()

        if self.time_since_update != 0:  # in case the server is slow
            self.pos += self.vel * self.TIME_STEP
        self.time_since_update += 1

    def _prepare_redraw_image(self) -> None:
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
