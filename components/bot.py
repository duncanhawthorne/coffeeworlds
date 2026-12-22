import math
from pygame import Vector2
from typing import Any

from game_state import runtime, world
from sound import pistolfire
from utils import (
    choose_clock,
    distance,
    find_angle,
    find_next,
    score_rank,
)
from .man import Man


class Bot(Man):
    def __init__(self, image_path: Any = 0, secondary_image_path: Any = None) -> None:
        super().__init__(image_path, secondary_image_path)
        self.anticlockwise = 0
        self._best = Vector2(0, 0)
        self.last_test: str | int = 0
        self._touching = 0
        self._touching_count = 0
        self._target_found = 0
        self._target: Any
        try:
            self._target = world.man.spawn_pos
        except AttributeError:
            self._target = Vector2()

    def _update_target(self, target_pos: Vector2) -> None:
        if (
            self._touching == 0 and self._target_found == 1
        ):  # youve only got there once youve left a wall
            if distance(self.pos, target_pos) <= 30:
                self._target_found = 0

        if self._touching == 0 or self._target_found == 0:
            if (
                len(self.flag_bag) != 0
            ):  # so updates if get new flag#should only do this once, as soon as disconnects from wall
                self._target = self.spawn_pos
                self._target_found = 1
                self._touching = 0
            if (
                runtime.while_count >= 10 and self.flag.pos != self.spawn_pos
            ):  # littel start up hack
                # go and rescue your flag, higher priority (ie later) than capturing enemy's flag
                # should be your flag but rather the network image of your flag?
                self._target = self.flag.holder if self.flag.flag_taken else self.flag
                self._target_found = 1
                self._touching = 0  # to break off objects

        if self._target_found == 0:
            candidates = [
                target
                for player in world.players
                if player is not self
                for target in (player, player.flag)
            ]
            distances = [distance(item.pos, self.pos) for item in candidates]

            # fixme all nonsense, not even comparing distances#####THIS IS A SERIOUS FIXME
            for candidate, dist in zip(candidates, distances):
                if score_rank(dist, distances) == 1:
                    self._target = candidate

            if self._target == world.man:  # bodge safety
                self._target = world.man.pos.copy()

            self._target_found = 1
            self._touching = 2

    def _update_movement(self, target_pos: Vector2) -> None:
        if self._touching == 2:
            if self._touching_count >= 4:
                self._touching = 0
            self._touching_count += 1
        else:
            self._touching_count = 0

        if self._touching == 0 and self.last.hit_sides.any():
            choose_clock(self)
            self._best.update(self.pos)
            self._touching = 1

        delta = target_pos - self.pos
        moving_away_from_wall = (
            (self.last.hit_sides.t and delta.y > 0)
            or (self.last.hit_sides.b and delta.y < 0)
            or (self.last.hit_sides.l and delta.x > 0)
            or (self.last.hit_sides.r and delta.x < 0)
        )
        if moving_away_from_wall and distance(self.pos, target_pos) < distance(
            self._best, target_pos
        ):
            self._touching = 2

        if self._touching == 1:
            if distance(self.pos, target_pos) < distance(self._best, target_pos):
                self._best.update(self.pos)
            next_pos = find_next(self)
            self.angle = find_angle(self.pos, next_pos)
            speed = 42.0
        # role around
        else:
            self.angle = find_angle(self.pos, target_pos)
            dist = distance(self.pos, target_pos)
            # only slows down when gets close
            speed = 70 * dist / 400 if dist <= 100 else 70.0

        self.vel_override.update(
            speed * math.sin(self.angle),
            speed * math.cos(self.angle),
        )
        self.modified.update(1, 1)

    def _try_fire(self) -> None:
        if (
            self._target in world.players
            and runtime.while_count % 10 == 0  # not such rapid firing
            and self.projectile.has_hit  # make sure in sync
        ):
            self.fire_bullet(
                500, False, pistolfire, distance(self.pos, world.man.pos)
            )  # possible fix me, changed from self.projectile.scale

    def update(self) -> None:
        if self in world.bots:
            self._preupdate()
        super().update()

    def _preupdate(self) -> None:
        target_pos = self._target.pos if hasattr(self._target, "pos") else self._target
        self._update_target(target_pos)
        self._update_movement(target_pos)
        self.gun.angle = math.pi + find_angle(self.pos, target_pos)
        self.projectile.force.y += 22 * world.man.scale / 100
        self._try_fire()
