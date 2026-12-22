import math
from typing import Any

from pygame import Vector2

from game_state import world
from sound import hookfire, hookhit
from utils import distance

from .beam import Beam


class Hook(Beam):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.end = Vector2(0, 0)
        self.distance = 0.0
        self.pressing_button3 = False

    def update(self) -> None:
        if (
            self.were_going
            or (not self.were_going and self.frame_count < self.max_frame)
        ) and self.pressing_button3:
            self._update_beam_geometry(self.parent.pos, self.parent.cross.pos)

            try:  # crash if too big
                self.otherscale = 600 / (self.scale - 1) + 1
            except ZeroDivisionError:
                self.otherscale = 600

            if self.frame_count < self.max_frame:
                self.frame_count += 1
            if self.frame_count == self.max_frame:
                if self.parent.hook_hit_count == 1:
                    hookfire.stop()
                    hookhit.play(distance(self.pos, world.man.pos))
                    self.parent.hook_hit_count = 2
                if self.parent.hook_hit_count == 0:
                    self.parent.hook_hit_count = 1
        else:
            self._reset_beam()

    def _beam_width(self) -> int:
        try:
            return int(
                math.fabs(
                    int(
                        self.otherscale
                        * (self.parent.scale * 5 / self.parent.orig_size.y)
                    )
                    + 1
                )
            )
        except (ValueError, OverflowError):
            return 50
