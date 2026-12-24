from __future__ import annotations

from typing import Any

from pygame import Vector2

from world import world

from .hit_sides import Axis, HitSides, Side
from .previous_state import PreviousState
from .transformable import Transformable


class PhysicsBody(Transformable):
    """Transformable sprite with velocity, forces, friction, and solid wall collision."""

    TIME_STEP = 0.2  # time step
    FRICTION = 0.1
    GROUND_FRICTION_MULTIPLIER = 1.0  # more friction if you are running on the bottom

    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._vel = Vector2(0.0, 0.0)
        self._vel_override = Vector2(0.0, 0.0)
        self._force = Vector2(0.0, 0.0)

        self._scale_increment = 0.0
        self._modified = Vector2(0, 0)

        self._hit_sides = HitSides()
        self._last_hit_object: Any = None
        self.last = PreviousState()

    def _check_side_collision(
        self, axis: Axis, direction: int, side: Side, max_frac: int
    ) -> None:
        h = self.height()
        vel = self._vel.x if axis is Axis.X else self._vel.y
        for frac in range(max_frac + 1):
            step = vel * self.TIME_STEP * (frac / max_frac)
            if axis is Axis.X:
                edge_x = self.pos.x + direction * (self.scale / 2) + step
                points = (
                    Vector2(edge_x, self.pos.y),
                    Vector2(edge_x, self.pos.y - h / 4.0),
                    Vector2(edge_x, self.pos.y + h / 4.0),
                )
            else:
                edge_y = self.pos.y + direction * (h / 2) + step
                points = (
                    Vector2(self.pos.x, edge_y),
                    Vector2(self.pos.x - self.scale / 4.0, edge_y),
                    Vector2(self.pos.x + self.scale / 4.0, edge_y),
                )
            hit = next(
                (
                    obj
                    for p in points
                    if (obj := world.solid_at(p, ignore=self)) is not None
                ),
                None,
            )
            if hit is not None:
                self._last_hit_object = hit
                self._hit_sides.set(side, True)
                if side is Side.BOTTOM:
                    self._jump_count = 0
                if direction * vel >= 0:
                    if axis is Axis.X:
                        self._vel.x *= frac / max_frac
                    else:
                        self._vel.y *= frac / max_frac
                break

        if axis is Axis.X and direction * self._vel.x >= 0:
            self.pos.x += self._vel.x * self.TIME_STEP
        elif axis is Axis.Y and direction * self._vel.y >= 0:
            self.pos.y += self._vel.y * self.TIME_STEP

    def _push_from_wall_on_grow(
        self, side: Side, probe_offset: Vector2, shift: Vector2
    ) -> None:
        if self._hit_sides.get(side) and not world.solid_at(
            self.pos + probe_offset, ignore=self
        ):
            self.pos += shift

    def _apply_forces(self) -> None:
        pass

    def _pre_physics(self) -> None:
        pass

    def _should_collide(self) -> bool:
        return False

    def _post_collision(self) -> None:
        pass

    def _post_grow(self, scale_difference: float) -> None:
        pass

    def _update_color(self) -> None:
        pass

    def update(self) -> None:  # man and otherss
        self._apply_forces()
        self._pre_physics()

        self.last.scale = self.scale  # fixme, move to end of update?
        self.scale = self.scale * (100 + self._scale_increment) / 100

        scale_difference = self.scale - self.last.scale

        # add forces together
        # variable forces already added in, so these must be adding not absolute!
        if self in world.man_and_bots or self in world.clones:
            # friction, based on velocity
            self._force.y += -self._vel.y * self.FRICTION / 5  # /10
            x_friction = (
                self.FRICTION * self.GROUND_FRICTION_MULTIPLIER
                if self.last.hit_sides.bottom
                else self.FRICTION
            )
            self._force.x += -self._vel.x * x_friction

        # calculate new velocity based on acceleration
        self._vel += 2 * self._force * self.TIME_STEP

        # apply non-physical absolute velocities
        if self._modified.x == 1:
            self._vel.x = self._vel_override.x
        if self._modified.y == 1:
            self._vel.y = self._vel_override.y

        max_frac = (
            int(max(abs(self._vel.x), abs(self._vel.y)) / 20) + 1
        )  # plus 1 to stop zero division#the faster you go, the more it will stop you going through walls. (can still go through really thin walls though)
        # print max_frac

        if self._should_collide():
            self._check_side_collision(Axis.X, 1, Side.RIGHT, max_frac)
            self._check_side_collision(Axis.X, -1, Side.LEFT, max_frac)
            self._check_side_collision(Axis.Y, 1, Side.BOTTOM, max_frac)
            self._check_side_collision(Axis.Y, -1, Side.TOP, max_frac)

        else:
            self.pos += self._vel * self.TIME_STEP

        self._post_collision()

        # this could be the thing blocking shooting when you are stuck between walls
        if (
            (self in world.man_and_bots or self in world.clones)
            and self._hit_sides.is_pinched()
            and scale_difference > 0
        ):  # not perfect, it should check if expanding is going to make it collide, rather than whether t is colliding already
            self.scale = self.last.scale
            scale_difference = 0

        if scale_difference > 0:  # so when you shrink, just shrinks to the center
            aspect = self.height() / self.width()
            dy_probe = (self.scale + scale_difference) * aspect / 2
            dy_shift = scale_difference * aspect / 2
            dx_probe = self.scale + scale_difference
            dx_shift = scale_difference / 2

            self._push_from_wall_on_grow(
                Side.BOTTOM, Vector2(0, -dy_probe), Vector2(0, -dy_shift)
            )
            self._push_from_wall_on_grow(
                Side.TOP, Vector2(0, dy_probe), Vector2(0, dy_shift)
            )
            self._push_from_wall_on_grow(
                Side.LEFT, Vector2(dx_probe, 0), Vector2(dx_shift, 0)
            )
            self._push_from_wall_on_grow(
                Side.RIGHT, Vector2(-dx_probe, 0), Vector2(-dx_shift, 0)
            )

        self._post_grow(scale_difference)

        self._update_color()

        self.last.capture_post_update(self._vel, self._hit_sides)

        # reset
        self._vel_override.update(0, 0)
        self._force.update(0, 0)
        self._modified.update(0, 0)

        self._hit_sides.reset()
