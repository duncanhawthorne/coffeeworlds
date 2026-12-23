import math
from typing import Any

from world import world
from utils import distance

from .physics_body import PhysicsBody


class Bullet(PhysicsBody):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._explode: Any = None
        self._explode_count = 1
        self._explosive = False
        self._has_hit = True

    def _apply_forces(self) -> None:
        if self is self.parent._projectile and self.parent not in world.bots:
            self._force.y += 22 * self.parent.scale / 100

    def _pre_physics(self) -> None:
        self.scale = self.parent.scale / 290 * 75

    def _should_collide(self) -> bool:
        return not self._has_hit

    def _post_collision(self) -> None:
        if self._hit_sides.any():
            self._has_hit = True
            hit_target = self._last_hit_object
            if (
                self.parent in world.man_and_bots
                and hit_target in world.players
                and [hit_target, self.parent] not in world.list_of_deaths
            ):
                world.list_of_deaths.append([hit_target, self.parent])
        if self._has_hit:  # ie if it is a bullet, which has hit an object, ie ignore complicated bit above, and override
            if self._explode_count == 0:
                self._explode.play(distance(self.pos, world.man.pos))
                self._explode_count = 1

                if self._explosive:
                    # need to abstract into setblack, for many backgrounds
                    world.visual_map.destroy(self.pos.x, self.pos.y, self)

            self.pos.update(self.parent.pos)
            self._vel.update(0, 0)
        else:
            self._explode_count = 0

        self._angle = math.pi + math.atan2(self._vel.x, self._vel.y)

    def _prepare_redraw_image(self) -> None:
        self.image = self._make_tinted_surface()
