import math
from typing import Any

from pygame import Vector2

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
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.anticlockwise = 0
        self.clone_count = 0
        self.best = Vector2(0, 0)
        self.last_test: str | int = 0
        self.touching = 0
        self._touching_count = 0
        self.target_found = 0
        self.target: Any
        try:
            self.target = world.man.init
        except AttributeError:
            self.target = Vector2()

    def preupdate(self) -> None:
        target_pos = self.target.pos if hasattr(self.target, "pos") else self.target

        if self.touching == 0:  # youve only got there once youve left a wall
            if self.target_found == 1:
                if distance(self.pos, target_pos) <= 30:
                    self.target_found = 0

        if self.touching == 0 or self.target_found == 0:
            if (
                len(self.flag_bag) != 0
            ):  # so updates if get new flag#should only do this once, as soon as disconnects from wall
                # self.target_found == 0
                self.target = self.init
                self.target_found = 1
                self.touching = 0

        if self.touching == 0 or self.target_found == 0:
            if runtime.while_count >= 10:  # littel start up hack
                if (
                    self.flag.pos != self.init
                ):  # go and rescue your flag, higher priority (ie later) than capturing enemy's flag
                    # should be your flag but rather the network image of your flag?
                    if self.flag.flag_taken:
                        self.target = self.flag.holder
                    else:
                        self.target = self.flag
                    self.target_found = 1
                    self.touching = 0  # to break off objects

        if self.target_found == 0:  # and 1==2:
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
                    self.target = candidate

            if self.target == world.man:  # bodge safety
                self.target = world.man.fixed

            self.target_found = 1
            self.touching = 2

        if self.touching == 2:
            if self._touching_count >= 4:
                self.touching = 0
            self._touching_count += 1

        else:
            self._touching_count = 0

        if self.touching == 0:
            if self.last_hit_sides.any():
                choose_clock(self)
                self.best.update(self.pos)
                self.touching = 1

        delta = target_pos - self.pos
        moving_away_from_wall = (
            (self.last_hit_sides.t == 1 and delta.y > 0)
            or (self.last_hit_sides.b == 1 and delta.y < 0)
            or (self.last_hit_sides.l == 1 and delta.x > 0)
            or (self.last_hit_sides.r == 1 and delta.x < 0)
        )
        if moving_away_from_wall and distance(self.pos, target_pos) < distance(
            self.best, target_pos
        ):
            self.touching = 2

        if self.touching == 1:
            bob = 0
            if distance(self.pos, target_pos) < distance(self.best, target_pos):
                self.best.update(self.pos)
            next_pos = find_next(self)
            # debug_draw(next_pos.x, next_pos.y)
            self.angle = find_angle(self.pos, next_pos)

            # self.xf += 70*math.sin(self.angle)*20/200*2*3/20
            # self.yf += 70*math.cos(self.angle)*20/200*2*3/20
            self.v.update(
                70 * math.sin(self.angle) * 20 / 200 * 2 * 3,
                70 * math.cos(self.angle) * 20 / 200 * 2 * 3,
            )

        # role around
        else:
            self.angle = find_angle(self.pos, target_pos)
            if distance(self.pos, target_pos) <= 100:  # only slows down when gets close
                bob = 0
                ##self.xf += 70*math.sin(self.angle)*distance_2(self.c, self.d, self.x, self.y)/200/2/20
                ##self.yf += 70*math.cos(self.angle)*distance_2(self.c, self.d, self.x, self.y)/200/2/20
                dist = distance(target_pos, self.pos)
                self.v.update(
                    70 * math.sin(self.angle) * dist / 200 / 2,
                    70 * math.cos(self.angle) * dist / 200 / 2,
                )
            else:
                bob = 0
                ##self.xf += 70*math.sin(self.angle)*2/2/20
                ##self.yf += 70*math.cos(self.angle)*2/2/20
                self.v.update(
                    70 * math.sin(self.angle) * 2 / 2,
                    70 * math.cos(self.angle) * 2 / 2,
                )

        if bob == 0:
            self.modified.update(1, 1)

        self.gun.angle = math.pi + find_angle(self.pos, target_pos)
        self.b.force.y += 22 * world.man.scale / 100 * world.master_scale

        if self.target in world.players:
            if (
                runtime.while_count // 10 - runtime.while_count / 10 == 0
            ):  # not such rapid firing
                if self.b.has_hit:  # make sure in sync
                    self.b.explode_count = 0
                    self.b.explosive = False
                    pistolfire.play(distance(self.pos, world.man.pos))
                    self.b.has_hit = False
                    self.b.angle = self.gun.angle
                    self.b.pos.update(int(self.pos.x), int(self.pos.y))
                    self.b.v.update(
                        int(500 * -math.sin(self.gun.angle) * (self.scale / 100))
                        * world.master_scale
                        + self.last_vel.x,
                        int(500 * -math.cos(self.gun.angle) * (self.scale / 100))
                        * world.master_scale
                        + self.last_vel.y,
                    )  # possible fix me, changed from self.b.scale

                    self.b.modified.update(1, 1)
