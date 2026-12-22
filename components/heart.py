from collections.abc import Callable
from typing import Any

from game_state import display, world
from sound import gotlife
from utils import distance

from .ground import Ground


class Heart(Ground):
    def __init__(
        self, image_path: Any = 0, secondary_image_path: Any = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self.secondary_image = self.secondary_original.copy()
        self.full_state = 1
        self.time_since_last_health = 9000
        self.catch_count = 0

    def _swap_images(self) -> None:
        self.image, self.secondary_image = self.secondary_image, self.image

    def tick_pickup(self, on_heal: Callable[[Any], None]) -> None:
        if self.time_since_last_health < 900:
            self.time_since_last_health += 1
            self.catch_count = 0
        else:
            if self.full_state == 0:
                self._swap_images()
                self.full_state = 1
            if self.full_state == 1:
                for item in world.home:
                    if (
                        distance(item.pos, self.pos)
                        <= self.width() / 2 + item.scale / 2
                    ):
                        if self.catch_count == 0:
                            gotlife.play(0)
                            if item is world.man:
                                display.blur = 0  # hacky
                            self.catch_count = 1
                        self._swap_images()  # doesnt work with scaling, shoudl replace original#fixme
                        self.time_since_last_health = 0
                        on_heal(item)  # should be based on scale fixme
                        self.full_state = 0
