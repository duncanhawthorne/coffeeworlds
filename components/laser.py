import math
from typing import Any

import pygame
from pygame import Vector2

from game_state import input_state, world
from sound import laserfire
from utils import distance, find_angle, is_black, scr_pos

from .beam import Beam


class Laser(Beam):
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

            self._update_beam_geometry(self.start, self.lasercross)

            if self.framecount == self.maxframe:
                if self.lasercount == 0:
                    if self.secondfirecount == 0:
                        if is_black(scr_pos(self.end)):
                            self.parent.gun2.laser1.on = True
                            self.secondfirecount = 1
            if self.framecount < self.maxframe + 1:
                self.framecount += 1
            else:  # can never get here? fixme#we must be able to, as it runs this bit, but how?
                self._check_beam_kill()

            if self.redraw():
                self._render_beam(int(self.parent.scale / 6))

                self.rect = self.image.get_rect()
                self.rect.center = scr_pos(self.pos)

            self.scale /= world.master_scale

        else:
            self._reset_beam()
