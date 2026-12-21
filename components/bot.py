import math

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
    def preupdate(self) -> None:
        target_pos = self.target.pos if hasattr(self.target, "pos") else self.target

        if self.touching == 0:  # youve only got there once youve left a wall
            if self.targetfound == 1:
                if distance(self.pos, target_pos) <= 30:
                    self.targetfound = 0

        if self.touching == 0 or self.targetfound == 0:
            if (
                len(self.flagbag) != 0
            ):  # so updates if get new flag#should only do this once, as soon as disconnects from wall
                # self.targetfound == 0
                self.target = self.init
                self.targetfound = 1
                self.touching = 0

        if self.touching == 0 or self.targetfound == 0:
            if runtime.while_count >= 10:  # littel start up hack
                if (
                    self.flag.x != self.init.x or self.flag.y != self.init.y
                ):  # go and rescue your flag, higher priority (ie later) than capturing enemy's flag
                    # should be your flag but rather the network image of your flag?
                    if self.flag.flagtaken == 1:
                        self.target = self.flag.holder
                    else:
                        self.target = self.flag
                    self.targetfound = 1
                    self.touching = 0  # to break off objects

        if self.targetfound == 0:  # and 1==2:
            possibles = [[], []]
            for player in world.players:
                if player is not self:
                    possibles[0].append(player)
                    possibles[0].append(player.flag)

            for item in possibles[0]:
                possibles[1].append(distance(item.pos, self.pos))

            # fixme all nonsense, not even comparing distances#####THIS IS A SERIOUS FIXME
            for i in range(len(possibles[1])):
                if score_rank(possibles[1][i], possibles[1]) == 1:
                    self.target = possibles[0][i]

            if self.target == world.man:  # bodge safety
                self.target = world.man.fixed

            self.targetfound = 1
            self.touching = 2

        if self.touching == 2:
            if self.touchingcount >= 4:
                self.touching = 0
            self.touchingcount += 1

        else:
            self.touchingcount = 0

        if self.touching == 0:
            if (
                self.hashitlastt == 1
                or self.hashitlastb == 1
                or self.hashitlastl == 1
                or self.hashitlastr == 1
            ):
                choose_clock(self)
                self.best.x = self.x
                self.best.y = self.y
                self.touching = 1

        if self.hashitlastt == 1:
            if target_pos.y - self.y > 0:
                if distance(self.pos, target_pos) < distance(self.best, target_pos):
                    self.touching = 2
        if self.hashitlastb == 1:
            if target_pos.y - self.y < 0:
                if distance(self.pos, target_pos) < distance(self.best, target_pos):
                    self.touching = 2
        if self.hashitlastl == 1:
            if target_pos.x - self.x > 0:
                if distance(self.pos, target_pos) < distance(self.best, target_pos):
                    self.touching = 2
        if self.hashitlastr == 1:
            if target_pos.x - self.x < 0:
                if distance(self.pos, target_pos) < distance(self.best, target_pos):
                    self.touching = 2

        if self.touching == 1:
            bob = 0
            if distance(self.pos, target_pos) < distance(self.best, target_pos):
                self.best.update(self.pos)
            a, b = find_next(self)
            # debug_draw(a, b)
            self.angle = find_angle(self.pos, Vector2(a, b))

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
                if self.b.hashit == 1:  # make sure in sync
                    self.b.explodecount = 0
                    self.b.explosive = 0
                    pistolfire.play(distance(self.pos, world.man.pos))
                    self.b.hashit = 0
                    self.b.angle = self.gun.angle
                    self.b.pos.update(int(self.x), int(self.y))
                    self.b.v.update(
                        int(500 * -math.sin(self.gun.angle) * (self.scale / 100))
                        * world.master_scale
                        + self.last_vel.x,
                        int(500 * -math.cos(self.gun.angle) * (self.scale / 100))
                        * world.master_scale
                        + self.last_vel.y,
                    )  # possible fix me, changed from self.b.scale

                    self.b.modified.update(1, 1)
