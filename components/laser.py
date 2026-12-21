import math
from typing import Any

import pygame
from pygame import Vector2

from game_state import input_state, world
from sound import laserfire
from utils import distance, find_angle, is_black, scr_pos

from .base import Base


class Laser(Base):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.start = Vector2(0, 0)
        self.end = Vector2(0, 0)
        self.lasercross = Vector2(0, 0)
        self.remembered = Vector2(0, 0)
        self.lasercount = 0
        self.tmpangle = 0.0
        self.secondfirecount = 0
        self.reachedi = 0

    def update(self) -> None:
        if self.on and not self.onlast:
            self.start = Vector2()
            if self.lasercount == 0:
                laserfire.play(distance(self.pos, input_state.focused.pos))
                self.start.update(self.parent.pos)
                self.tmpangle = math.pi + self.parent.gun.angle
                self.secondfirecount = 0
                self.reachedi = 0
            if self.lasercount == 1:  # for bounces
                self.start.update(self.parent.gun2.laser0.remembered)
                if (
                    math.pi + math.pi / 4
                    >= self.parent.gun2.laser0.tmpangle % (2 * math.pi)
                    >= math.pi - math.pi / 4
                ):
                    self.tmpangle = math.pi - (self.parent.gun2.laser0.tmpangle - 0)
                # print "top"
                elif (math.pi + self.parent.gun2.laser0.tmpangle) % (
                    2 * math.pi
                ) <= math.pi / 2 + math.pi / 4 and (
                    math.pi + self.parent.gun2.laser0.tmpangle
                ) % (2 * math.pi) >= math.pi / 2 - math.pi / 4:
                    self.tmpangle = (
                        math.pi
                        + 3 / 2 * math.pi
                        + (3 * math.pi / 2 - self.parent.gun2.laser0.tmpangle)
                    )
                # print "left"
                elif (math.pi + self.parent.gun2.laser0.tmpangle) % (
                    2 * math.pi
                ) <= math.pi + math.pi / 4 and (
                    math.pi + self.parent.gun2.laser0.tmpangle
                ) % (2 * math.pi) >= math.pi - math.pi / 4:
                    self.tmpangle = (
                        math.pi + math.pi + (math.pi - self.parent.gun2.laser0.tmpangle)
                    )
                # print "bottom"
                elif (math.pi + self.parent.gun2.laser0.tmpangle) % (
                    2 * math.pi
                ) <= 3 / 2 * math.pi + math.pi / 4 and (
                    math.pi + self.parent.gun2.laser0.tmpangle
                ) % (2 * math.pi) >= 3 / 2 * math.pi - math.pi / 4:
                    # print "right"
                    self.tmpangle = (
                        3 / 2 * math.pi - self.parent.gun2.laser0.tmpangle + math.pi / 2
                    )
                else:
                    # print (self.parent.gun2.laser0.tmpangle) % (2*math.pi)
                    print("this shoudnt have happened")
                    self.tmpangle = math.pi / 2

            for i in range(int(70 * self.parent.scale / 32 * world.master_scale * 1.5)):
                self.weregoing = False
                self.framecount = 1
                self.lasercross.x, self.lasercross.y = (
                    self.start.x + math.sin(self.tmpangle) * i * 5,
                    self.start.y + math.cos(self.tmpangle) * i * 5,
                )
                self.reachedi = i

                if is_black(scr_pos(self.lasercross)):
                    break

                else:
                    self.remembered = Vector2(self.lasercross)

            self.on = False
        self.onlast = self.on

        self.maxframe = 3

        if self.weregoing or (
            not self.weregoing and self.framecount < self.maxframe + 1
        ):  # and self.pressingbutton1 == 1:
            self.scale *= world.master_scale

            self.firingstate = True
            self.end = self.start + (self.framecount / self.maxframe) * (
                self.lasercross - self.start
            )

            self.pos.update((self.end + self.start) / 2)
            self.scale = distance(self.end, self.start)
            self.angle = find_angle(
                self.start, self.end
            )  # same as if used cross coordinates

            if self.framecount == self.maxframe:
                if self.lasercount == 0:
                    if self.secondfirecount == 0:
                        if is_black(scr_pos(self.end)):
                            self.parent.gun2.laser1.on = True
                            self.secondfirecount = 1
            if self.framecount < self.maxframe + 1:
                self.framecount += 1
            else:  # can never get here? fixme#we must be able to, as it runs this bit, but how?
                input_state.hitter = self.parent
                is_black(
                    scr_pos(self.end)
                )  # should be true#just here to get isblackobject output
                if (
                    input_state.is_black_object in world.bots
                    or input_state.is_black_object in world.opponents
                ):
                    if (
                        not [input_state.is_black_object, self.parent]
                        in world.list_of_deaths
                    ):  # only add new deaths.
                        world.list_of_deaths.append(
                            [input_state.is_black_object, self.parent]
                        )

            if self.redraw():
                self.image = self.original
                self.image = pygame.transform.scale(
                    self.image, (int(self.parent.scale / 6), int(math.fabs(self.scale)))
                )

                self.image.fill(self.parent.color, None)
                self.image = pygame.transform.rotate(
                    self.image, math.degrees(self.angle)
                )

                self.rect = self.image.get_rect()
                self.rect.center = scr_pos(self.pos)

            self.scale /= world.master_scale

        else:
            self.parent.hookhitcount = 0
            self.firingstate = False
            self.pos.update(self.parent.pos)  # ie inside the parent
            self.image = pygame.transform.scale(self.original, (0, 0))  # ie disappear
            self.rect = self.image.get_rect()
            self.rect.center = scr_pos(self.pos)
