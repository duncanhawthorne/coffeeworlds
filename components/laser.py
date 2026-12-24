import math
from pygame import Vector2

from input_handler import input_state
from sound import laserfire
from utils import distance
from world import world
from .beam import Beam


class Laser(Beam):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._duration = 3 / 60  # seconds (equivalent to 3 frames at 60 FPS)
        self._elapsed = self._duration + 1.0
        self._on_last = False
        self._start = Vector2(0, 0)
        self._laser_cross = Vector2(0, 0)
        self._remembered = Vector2(0, 0)
        self._laser_count = 0
        self._tmp_angle = 0.0
        self._second_fire_count = 0

    def update(self, dt: float) -> None:
        if self._on and not self._on_last:
            if self._laser_count == 0:
                laserfire.play(distance(self.pos, input_state.focused.pos))
                self._start.update(self.parent.pos)
                self._tmp_angle = math.pi + self.parent._gun._angle
                self._second_fire_count = 0
            if self._laser_count == 1:  # for bounces
                laser0 = self.parent._loadout.laser0
                self._start.update(laser0._remembered)
                angle = laser0._tmp_angle
                norm = angle % (2 * math.pi)
                flipped = (math.pi + angle) % (2 * math.pi)
                if 3 * math.pi / 4 <= norm <= 5 * math.pi / 4:
                    self._tmp_angle = math.pi - angle  # top
                elif math.pi / 4 <= flipped <= 3 * math.pi / 4:
                    self._tmp_angle = 4 * math.pi - angle  # left
                elif 3 * math.pi / 4 <= flipped <= 5 * math.pi / 4:
                    self._tmp_angle = 3 * math.pi - angle  # bottom
                elif 5 * math.pi / 4 <= flipped <= 7 * math.pi / 4:
                    self._tmp_angle = 2 * math.pi - angle  # right
                else:
                    print("this shoudnt have happened")
                    self._tmp_angle = math.pi / 2

            steps = int(70 * self.parent.scale / 32 * 1.5)
            if steps > 0:
                self._elapsed = 0.0
            _, hit_point, last_clear, _ = self.raycast(
                self._start, self._tmp_angle, steps, ignore=self.parent
            )
            if hit_point is not None:
                self._laser_cross.update(hit_point)
            if last_clear is not None:
                self._remembered = Vector2(last_clear)

            if self._laser_count == 1:
                self._on = False
        self._on_last = self._on

        if self._elapsed < self._duration:
            self._elapsed = min(self._duration, self._elapsed + dt)
            self._update_beam_geometry(self._start, self._laser_cross)
            self._check_beam_kill()

            if (
                self._elapsed >= self._duration
                and self._laser_count == 0
                and self._second_fire_count == 0
                and world.solid_at(self._end, ignore=self.parent)
            ):
                self.parent._loadout.laser1._on = True
                self._second_fire_count = 1
        else:
            self._reset_beam()
