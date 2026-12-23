from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from display import display
from world import world
from sound import gotlife
from utils import distance

from .base import Base

if TYPE_CHECKING:
    from .man import Man


class Heart(Base):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._secondary_image = self._secondary_original.copy()
        self._full_state = 1
        self._time_since_last_health = 9000
        self._catch_count = 0

    def _swap_images(self) -> None:
        self.image, self._secondary_image = self._secondary_image, self.image

    def tick_pickup(self, on_heal: Callable[[Man], None]) -> None:
        if self._time_since_last_health < 900:
            self._time_since_last_health += 1
            self._catch_count = 0
        else:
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
                    self._time_since_last_health = 0
                    on_heal(item)  # should be based on scale fixme
                    self._full_state = 0

    def update(self) -> None:
        pass

    def render(self) -> None:
        self.rect = self.image.get_rect()
        self.rect.center = display.scr_pos(self.pos)
