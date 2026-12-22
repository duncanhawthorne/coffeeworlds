import math
from typing import Any

import utils
from game_state import world
from utils import distance

from .base import Base


class Bullet(Base):
    def __init__(
        self, image_path: Any = 0, secondary_image_path: Any = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self.explode: Any = None
        self.explode_count = 1
        self.explosive = False
        self.has_hit = True

    def apply_forces(self) -> None:
        if self is self.parent.projectile and self.parent not in world.bots:
            self.force.y += 22 * self.parent.scale / 100

    def _pre_physics(self) -> None:
        self.scale = self.parent.scale / 290 * 75
        self.scale_difference = 0

    def _should_collide(self) -> bool:
        return not self.has_hit

    def _post_collision(self) -> None:
        if self.hit_sides.any():
            self.has_hit = True
        if self.has_hit:  # ie if it is a bullet, which has hit an object, ie ignore complicated bit above, and override
            if self.explode_count == 0:
                self.explode.play(distance(self.pos, world.man.pos))
                self.explode_count = 1

                if self.explosive:
                    # need to abstract into setblack, for many backgrounds
                    utils.destroy(self.pos.x, self.pos.y, self)

            self.pos.update(self.parent.pos)
            self.vel.update(0, 0)
        else:
            self.explode_count = 0

        self.angle = math.pi + math.atan2(self.vel.x, self.vel.y)

    def _prepare_redraw_image(self) -> None:
        self.image = self._make_tinted_surface()
