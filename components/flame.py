import math
from typing import Any

import pygame
from pygame import Vector2

from game_state import input_state, runtime, world
from sound import saber
from utils import distance, find_angle, is_black, scr_pos

from .beam import Beam


class Flame(Beam):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.end = Vector2(0, 0)

    def update(self) -> None:
        if self.on:
            self.were_going = True

            pressing_button1 = True
        else:
            pressing_button1 = False
            self.were_going = False
            self.frame_count = 1
        # saber.stop()

        if (
            self.were_going
            or (not self.were_going and self.frame_count < self.max_frame)
        ) and pressing_button1:
            if runtime.while_count % 5 == 0:
                saber.play(distance(input_state.focused.pos, self.pos))

            flame_gun = self.parent.gun_list[3].gun
            tmpangle = (
                math.pi + flame_gun.angle
            )  # find_angle(man.x, man.y, *real_pos(mpx, mpy))#*to turn into tuple
            _, hit_point, _, _ = self.raycast(
                self.parent.pos,
                tmpangle,
                int(70 * self.parent.scale / 32 * world.master_scale / 2),
            )
            if hit_point is not None:
                flame_gun.flame_cross.update(hit_point)

            self.scale *= world.master_scale

            self._update_beam_geometry(self.parent.pos, flame_gun.flame_cross)

            if self.frame_count < self.max_frame:
                self.frame_count += 1
            else:
                self._check_beam_kill()

            self.render()
            self.scale /= world.master_scale

        else:
            self._reset_beam()

    def render(self) -> None:
        if self.redraw():
            self._render_beam(int(self.parent.scale / 6 * 1.5))

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos)
