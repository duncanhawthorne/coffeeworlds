import math

from pygame import Vector2

from input_handler import input_state
from sound import saber
from utils import distance

from .beam import Beam


class Flame(Beam):
    SOUND_INTERVAL = 5 / 60  # seconds (previously every 5 frames at 60 FPS)

    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._flame_cross = Vector2(0, 0)
        self._sound_timer = self.SOUND_INTERVAL

    def update(self, dt: float) -> None:
        if self._on:
            self._sound_timer += dt
            if self._sound_timer >= self.SOUND_INTERVAL:
                self._sound_timer %= self.SOUND_INTERVAL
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

            if self._elapsed < self._duration:
                self._elapsed = min(self._duration, self._elapsed + dt)
            else:
                self._check_beam_kill()
        else:
            self._elapsed = 0.0
            self._sound_timer = self.SOUND_INTERVAL
            self._reset_beam()

    def _beam_width(self) -> int:
        return int(self.parent.scale / 6 * 1.5)
