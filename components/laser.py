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
        self.laser_cross = Vector2(0, 0)
        self.remembered = Vector2(0, 0)
        self.laser_count = 0
        self.tmp_angle = 0.0
        self._second_fire_count = 0
        self._reached_i = 0

    def update(self) -> None:
        if self.on and not self.on_last:
            self.start = Vector2()
            if self.laser_count == 0:
                laserfire.play(distance(self.pos, input_state.focused.pos))
                self.start.update(self.parent.pos)
                self.tmp_angle = math.pi + self.parent.gun.angle
                self._second_fire_count = 0
                self._reached_i = 0
            if self.laser_count == 1:  # for bounces
                self.start.update(self.parent.gun2.laser0.remembered)
                angle = self.parent.gun2.laser0.tmp_angle
                norm = angle % (2 * math.pi)
                flipped = (math.pi + angle) % (2 * math.pi)
                if 3 * math.pi / 4 <= norm <= 5 * math.pi / 4:
                    self.tmp_angle = math.pi - angle  # top
                elif math.pi / 4 <= flipped <= 3 * math.pi / 4:
                    self.tmp_angle = 4 * math.pi - angle  # left
                elif 3 * math.pi / 4 <= flipped <= 5 * math.pi / 4:
                    self.tmp_angle = 3 * math.pi - angle  # bottom
                elif 5 * math.pi / 4 <= flipped <= 7 * math.pi / 4:
                    self.tmp_angle = 2 * math.pi - angle  # right
                else:
                    print("this shoudnt have happened")
                    self.tmp_angle = math.pi / 2

            steps = int(70 * self.parent.scale / 32 * world.master_scale * 1.5)
            if steps > 0:
                self.were_going = False
                self.frame_count = 1
            _, hit_point, last_clear, reached_i = self.raycast(
                self.start, self.tmp_angle, steps
            )
            if hit_point is not None:
                self.laser_cross.update(hit_point)
            if last_clear is not None:
                self.remembered = Vector2(last_clear)
            if reached_i is not None:
                self._reached_i = reached_i

            self.on = False
        self.on_last = self.on

        self.max_frame = 3

        if self.were_going or (
            not self.were_going and self.frame_count < self.max_frame + 1
        ):  # and self.pressingbutton1 == 1:
            self.scale *= world.master_scale

            self._update_beam_geometry(self.start, self.laser_cross)

            if self.frame_count == self.max_frame:
                if self.laser_count == 0:
                    if self._second_fire_count == 0:
                        if is_black(scr_pos(self.end)):
                            self.parent.gun2.laser1.on = True
                            self._second_fire_count = 1
            if self.frame_count < self.max_frame + 1:
                self.frame_count += 1
            else:  # can never get here? fixme#we must be able to, as it runs this bit, but how?
                self._check_beam_kill()

            if self.redraw():
                self._render_beam(int(self.parent.scale / 6))

                self.rect = self.image.get_rect()
                self.rect.center = scr_pos(self.pos)

            self.scale /= world.master_scale

        else:
            self._reset_beam()
