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
        self.pressingbutton1 = False
        self.end = Vector2(0, 0)

    def update(self) -> None:
        if self.on:
            self.weregoing = True

            self.pressingbutton1 = True
        else:
            self.pressingbutton1 = False
            self.weregoing = False
            self.framecount = 1
        # saber.stop()

        if (
            self.weregoing
            or (not self.weregoing and self.framecount < self.maxframe)
        ) and self.pressingbutton1:
            if runtime.while_count % 5 == 0:
                saber.play(distance(input_state.focused.pos, self.pos))

            tmpangle = (
                math.pi + self.parent.gun3.angle
            )  # find_angle(man.x, man.y, *real_pos(mpx, mpy))#*to turn into tuple
            for i in range(int(70 * self.parent.scale / 32 * world.master_scale / 2)):
                self.parent.gun3.flamecross.update(
                    self.parent.pos.x + math.sin(tmpangle) * i * 5,
                    self.parent.pos.y + math.cos(tmpangle) * i * 5,
                )

                if is_black(scr_pos(self.parent.gun3.flamecross)):
                    # saberhit.play(distance(focused,self))#doesnt work nicely fixme
                    break

            self.scale *= world.master_scale

            self._update_beam_geometry(self.parent.pos, self.parent.gun3.flamecross)

            if self.framecount < self.maxframe:
                self.framecount += 1
            else:
                self._check_beam_kill()

            if self.redraw():
                self._render_beam(int(self.parent.scale / 6 * 1.5))

            self.rect = self.image.get_rect()
            self.rect.center = scr_pos(self.pos)

            self.scale /= world.master_scale

        else:
            self._reset_beam()
