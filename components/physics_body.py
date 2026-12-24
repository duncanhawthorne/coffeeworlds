from __future__ import annotations

from typing import Any

from pygame import Vector2

from utils import Axis
from world import world

from .hit_sides import HitSides, Side
from .previous_state import PreviousState
from .transformable import Transformable


class PhysicsBody(Transformable):
    """Transformable sprite with velocity, forces, friction, and solid wall collision."""

    PHYSICS_RATE = 12.0  # physics units per second (0.2 per frame at 60 FPS)
    REF_FPS = 60.0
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
        self._probe_points = (Vector2(), Vector2(), Vector2())

    def _check_side_collision(
        self, axis: Axis, direction: int, side: Side, max_frac: int, step_dt: float
    ) -> None:
        h = self.height()
        vel = self._vel.x if axis is Axis.X else self._vel.y
        p0, p1, p2 = self._probe_points
        for frac in range(max_frac + 1):
            step = vel * step_dt * (frac / max_frac)
            if axis is Axis.X:
                edge_x = self.pos.x + direction * (self.scale / 2) + step
                p0.update(edge_x, self.pos.y)
                p1.update(edge_x, self.pos.y - h / 4.0)
                p2.update(edge_x, self.pos.y + h / 4.0)
            else:
                edge_y = self.pos.y + direction * (h / 2) + step
                p0.update(self.pos.x, edge_y)
                p1.update(self.pos.x - self.scale / 4.0, edge_y)
                p2.update(self.pos.x + self.scale / 4.0, edge_y)
            hit = next(
                (
                    obj
                    for p in self._probe_points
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
                    safe_frac = max(0, frac - 1) / max_frac
                    if axis is Axis.X:
                        self._vel.x *= safe_frac
                    else:
                        self._vel.y *= safe_frac
                break

        if axis is Axis.X and direction * self._vel.x >= 0:
            self.pos.x += self._vel.x * step_dt
        elif axis is Axis.Y and direction * self._vel.y >= 0:
            self.pos.y += self._vel.y * step_dt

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

    def update(self, dt: float) -> None:  # man and otherss
        step_dt = dt * self.PHYSICS_RATE
        self._apply_forces()
        self._pre_physics()

        self.last.scale = self.scale  # fixme, move to end of update?
        self.scale = self.scale * ((100 + self._scale_increment) / 100) ** (
            dt * self.REF_FPS
        )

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
        self._vel += 2 * self._force * step_dt

        # apply non-physical absolute velocities
        if self._modified.x == 1:
            self._vel.x = self._vel_override.x
        if self._modified.y == 1:
            self._vel.y = self._vel_override.y

        max_frac = (
            int(max(abs(self._vel.x), abs(self._vel.y)) * step_dt / 4) + 1
        )  # plus 1 to stop zero division#the faster you go, the more it will stop you going through walls. (can still go through really thin walls though)
        # print max_frac

        if self._should_collide():
            self._check_side_collision(Axis.X, 1, Side.RIGHT, max_frac, step_dt)
            self._check_side_collision(Axis.X, -1, Side.LEFT, max_frac, step_dt)
            self._check_side_collision(Axis.Y, 1, Side.BOTTOM, max_frac, step_dt)
            self._check_side_collision(Axis.Y, -1, Side.TOP, max_frac, step_dt)

        else:
            self.pos += self._vel * step_dt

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
            dx_probe = (self.scale + scale_difference) / 2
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
