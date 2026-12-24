import math
from typing import Any

from pygame import Vector2

from runtime import runtime
from sound import pistolfire
from utils import distance, find_angle, score_rank
from world import world

from .hit_sides import Side
from .man import Man

_FIND_NEXT_OFFSETS: dict[
    tuple[bool, Side], tuple[Side, tuple[int, int], tuple[int, int]]
] = {
    (True, Side.TOP): (Side.RIGHT, (1, 0), (0, 1)),
    (True, Side.BOTTOM): (Side.LEFT, (-1, 0), (0, -1)),
    (True, Side.LEFT): (Side.TOP, (0, -1), (1, 0)),
    (True, Side.RIGHT): (Side.BOTTOM, (0, 1), (-1, 0)),  # fixme origwidth
    (False, Side.TOP): (Side.LEFT, (-1, 0), (0, 1)),
    (False, Side.BOTTOM): (Side.RIGHT, (1, 0), (0, -1)),
    (False, Side.LEFT): (Side.BOTTOM, (0, 1), (1, 0)),
    (False, Side.RIGHT): (Side.TOP, (0, -1), (-1, 0)),  # fixme origwidth
}


class Bot(Man):
    STARTUP_DELAY = 10 / 60  # seconds (equivalent to 10 frames at 60 FPS)
    TOUCHING_DURATION = 4 / 60  # seconds (equivalent to 4 frames at 60 FPS)
    FIRE_COOLDOWN = 10 / 60  # seconds (equivalent to 10 frames at 60 FPS)

    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._anticlockwise = 0
        self._best = Vector2(0, 0)
        self._last_test: Side | None = None
        self._touching = 0
        self._touching_time = 0.0
        self._fire_timer = self.FIRE_COOLDOWN
        self._target_found = 0
        self._target: Any
        try:
            self._target = world.man.spawn_pos
        except AttributeError:
            self._target = Vector2()

    def _update_target(self, target_pos: Vector2) -> None:
        if (
            self._touching == 0
            and self._target_found == 1
            and distance(self.pos, target_pos) <= 30
        ):  # you've only got there once you've left a wall
            self._target_found = 0

        if self._touching == 0 or self._target_found == 0:
            if (
                len(self._flag_bag) != 0
            ):  # so updates if get new flag#should only do this once, as soon as disconnects from wall
                self._target = self.spawn_pos
                self._target_found = 1
                self._touching = 0
            if (
                runtime.elapsed_time >= self.STARTUP_DELAY
                and self._flag.pos != self.spawn_pos
            ):  # little start up hack
                # go and rescue your flag, higher priority (ie later) than capturing enemy's flag
                # should be your flag but rather the network image of your flag?
                self._target = (
                    self._flag._holder if self._flag._flag_taken else self._flag
                )
                self._target_found = 1
                self._touching = 0  # to break off objects

        if self._target_found == 0:
            candidates = [
                target
                for player in world.players
                if player is not self
                for target in (player, player._flag)
            ]
            distances = [distance(item.pos, self.pos) for item in candidates]

            # fixme all nonsense, not even comparing distances#####THIS IS A SERIOUS FIXME
            for candidate, dist in zip(candidates, distances, strict=False):
                if score_rank(dist, distances) == 1:
                    self._target = candidate

            if self._target == world.man:  # bodge safety
                self._target = world.man.pos.copy()

            self._target_found = 1
            self._touching = 2

    def _update_movement(self, target_pos: Vector2, dt: float) -> None:
        if self._touching == 2:
            if self._touching_time >= self.TOUCHING_DURATION:
                self._touching = 0
            self._touching_time += dt
        else:
            self._touching_time = 0.0

        if self._touching == 0 and self.last.hit_sides.any():
            self._choose_clock()
            self._best.update(self.pos)
            self._touching = 1

        delta = target_pos - self.pos
        moving_away_from_wall = (
            (self.last.hit_sides.top and delta.y > 0)
            or (self.last.hit_sides.bottom and delta.y < 0)
            or (self.last.hit_sides.left and delta.x > 0)
            or (self.last.hit_sides.right and delta.x < 0)
        )
        if moving_away_from_wall and distance(self.pos, target_pos) < distance(
            self._best, target_pos
        ):
            self._touching = 2

        if self._touching == 1:
            if distance(self.pos, target_pos) < distance(self._best, target_pos):
                self._best.update(self.pos)
            next_pos = self._find_next()
            self._angle = find_angle(self.pos, next_pos)
            speed = 42.0
        # role around
        else:
            self._angle = find_angle(self.pos, target_pos)
            dist = distance(self.pos, target_pos)
            # only slows down when gets close
            speed = 70 * dist / 400 if dist <= 100 else 70.0

        self._vel_override.update(
            speed * math.sin(self._angle),
            speed * math.cos(self._angle),
        )
        self._modified.update(1, 1)

    def _try_fire(self, dt: float) -> None:
        self._fire_timer += dt
        if (
            self._target in world.players
            and self._fire_timer >= self.FIRE_COOLDOWN  # not such rapid firing
            and self._projectile._has_hit  # make sure in sync
        ):
            self._fire_timer = 0.0
            self.fire_bullet(
                500, False, pistolfire, distance(self.pos, world.man.pos)
            )  # possible fix me, changed from self.projectile.scale

    def update(self, dt: float) -> None:
        if self.name == "clone" and self._state == 0:
            return
        if self in world.bots:
            self._preupdate(dt)
        super().update(dt)

    def _preupdate(self, dt: float) -> None:
        target_pos = self._target.pos if hasattr(self._target, "pos") else self._target
        self._update_target(target_pos)
        self._update_movement(target_pos, dt)
        self._gun._angle = math.pi + find_angle(self.pos, target_pos)
        self._projectile._force.y += 22 * world.man.scale / 100
        self._try_fire(dt)

    def _collide_point(self) -> Vector2 | None:
        if self.last.hit_sides.top:
            self._last_test = Side.TOP
            return Vector2(self.pos.x, self.pos.y - self.scale / 2)
        if self.last.hit_sides.bottom:
            self._last_test = Side.BOTTOM
            return Vector2(self.pos.x, self.pos.y + self.scale / 2)
        if self.last.hit_sides.left:
            self._last_test = Side.LEFT
            return Vector2(self.pos.x - self.height() / 2, self.pos.y)
        if self.last.hit_sides.right:
            self._last_test = Side.RIGHT
            return Vector2(self.pos.x + self.height() / 2, self.pos.y)

        if self._last_test is Side.TOP:
            return Vector2(self.pos.x, self.pos.y - self.scale / 2)
        if self._last_test is Side.BOTTOM:
            return Vector2(self.pos.x, self.pos.y + self.scale / 2)
        if self._last_test is Side.LEFT:
            return Vector2(self.pos.x - self.height() / 2, self.pos.y)
        if self._last_test is Side.RIGHT:
            return Vector2(self.pos.x + self.height() / 2, self.pos.y)

    # anticlockwise = 1
    def _find_next(self) -> Vector2:
        found = False
        tmpangle = math.pi + find_angle(self.pos, self._collide_point())
        count = 1
        circlefrac = 1 / 32
        a, b = self.pos.x, self.pos.y
        while not found:
            if self._anticlockwise == 1:
                tmpangle += 2 * math.pi * circlefrac
            else:
                tmpangle -= 2 * math.pi * circlefrac
            a, b = (
                self._collide_point()[0] + count * self.scale * math.sin(tmpangle),
                self._collide_point()[1] + count * self.scale * math.cos(tmpangle),
            )  # fixme, needs origwidth trciks
            if world.solid_at(Vector2(a, b), ignore=self):
                found = True
            count += circlefrac / 8

        entry = (
            _FIND_NEXT_OFFSETS.get((self._anticlockwise == 1, self._last_test))
            if self._last_test is not None
            else None
        )
        if entry is not None:
            check_side, clear_dir, blocked_dir = entry
            dx, dy = (
                blocked_dir if self.last.hit_sides.get(check_side) else clear_dir
            )
            return Vector2(a + dx * self.scale, b + dy * self.scale)

        return Vector2(a, b)

    def _choose_clock(self) -> None:
        plus = self._anticlockwise
        if self.last.hit_sides.top:
            plus = 1 if self._vel_override.x >= 0 else 0
        if self.last.hit_sides.bottom:
            plus = 0 if self._vel_override.x >= 0 else 1
        if self.last.hit_sides.left:
            plus = 0 if self._vel_override.y >= 0 else 1
        if self.last.hit_sides.right:
            plus = 1 if self._vel_override.y >= 0 else 0
        self._anticlockwise = plus
