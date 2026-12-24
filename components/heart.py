from __future__ import annotations

import network
from display import display
from sound import gotlife
from utils import distance
from world import world

from .base import Base


class Heart(Base):
    RESPAWN_SECONDS = 45.0

    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._secondary_image = self._secondary_original.copy()
        self._full_state = 1
        self._time_since_last_health = self.RESPAWN_SECONDS
        self._catch_count = 0

    def _swap_images(self) -> None:
        self.image, self._secondary_image = self._secondary_image, self.image

    def update(self, dt: float) -> None:
        if self._time_since_last_health < self.RESPAWN_SECONDS:
            self._time_since_last_health += dt
            self._catch_count = 0
            return

        if self._full_state == 0:
            self._swap_images()
            self._full_state = 1
        for item in world.man_and_bots:
            if distance(item.pos, self.pos) <= self.width() / 2 + item.scale / 2:
                if self._catch_count == 0:
                    gotlife.play(0)
                    if item is world.man:
                        display.blur = display.BLUR_OFF  # hacky
                    self._catch_count = 1
                self._swap_images()  # doesnt work with scaling, shoudl replace original#fixme
                self._time_since_last_health = 0.0
                if network.is_server_connected():
                    network.queue_heal(item.name)  # should be based on scale fixme
                else:
                    item.heal()
                self._full_state = 0
                break

    def render(self) -> None:
        self.rect = self.image.get_rect()
        self.rect.center = display.scr_pos(self.pos)
