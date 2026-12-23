import math
from typing import Any

from pygame import Vector2

from runtime import runtime
from input_handler import input_state
from sound import saber
from utils import distance

from .beam import Beam


class Flame(Beam):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._flame_cross = Vector2(0, 0)

    def update(self) -> None:
        if self._on:
            if runtime.while_count % 5 == 0:
                saber.play(distance(input_state.focused.pos, self.pos))

            flame_gun = self.parent._loadout.flame_gun
            tmpangle = (
                math.pi + flame_gun._angle
            )  # find_angle(man.x, man.y, *real_pos(mpx, mpy))#*to turn into tuple
            _, hit_point, _, _ = self.raycast(
                self.parent.pos,
                tmpangle,
                int(70 * self.parent.scale / 32 / 2),
                ignore=self.parent,
            )
            if hit_point is not None:
                self._flame_cross.update(hit_point)

            self._update_beam_geometry(self.parent.pos, self._flame_cross)

            if self._frame_count < self._max_frame:
                self._frame_count += 1
            else:
                self._check_beam_kill()
        else:
            self._frame_count = 1
            self._reset_beam()

    def _beam_width(self) -> int:
        return int(self.parent.scale / 6 * 1.5)
