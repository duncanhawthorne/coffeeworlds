import math

from game_state import input_state, runtime
from sound import saber
from utils import distance

from .beam import Beam


class Flame(Beam):
    def update(self) -> None:
        self.were_going = self.on
        if self.on:
            if runtime.while_count % 5 == 0:
                saber.play(distance(input_state.focused.pos, self.pos))

            flame_gun = self.parent.gun_list[3].gun
            tmpangle = (
                math.pi + flame_gun.angle
            )  # find_angle(man.x, man.y, *real_pos(mpx, mpy))#*to turn into tuple
            _, hit_point, _, _ = self.raycast(
                self.parent.pos,
                tmpangle,
                int(70 * self.parent.scale / 32 / 2),
            )
            if hit_point is not None:
                flame_gun.flame_cross.update(hit_point)

            self._update_beam_geometry(self.parent.pos, flame_gun.flame_cross)

            if self.frame_count < self.max_frame:
                self.frame_count += 1
            else:
                self._check_beam_kill()
        else:
            self.frame_count = 1
            self._reset_beam()

    def _beam_width(self) -> int:
        return int(self.parent.scale / 6 * 1.5)
