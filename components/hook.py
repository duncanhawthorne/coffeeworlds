import math

from display import display
from input_handler import input_state
from sound import hookfire, hookhit
from utils import distance, find_angle
from world import world

from .beam import Beam


class Hook(Beam):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._distance = 0.0
        self._is_hooked = False
        self._pressing_button3 = False
        self._otherscale = 0.0
        self._setup_done = False
        self._hit_count = 0

    def start_firing(self) -> None:
        self._pressing_button3 = True
        self._setup_done = False
        self._elapsed = 0.0

    def stop_firing(self) -> None:
        self._pressing_button3 = False

    def detach(self) -> None:
        self._is_hooked = False
        self._pressing_button3 = False

    def unlatch(self) -> None:
        self._is_hooked = False

    def sync_from_server(self, active: bool | int, sound_dist: float) -> None:
        if active == 1:
            if not self._pressing_button3:
                hookfire.play(sound_dist)
            self._is_hooked = True
            self._pressing_button3 = True
        else:  # ie it is a "-"
            self._is_hooked = False
            self._elapsed = 0.0
            self._pressing_button3 = False

    def update_input(self, aim_angle: float | None = None) -> None:
        man = self.parent
        if self._pressing_button3:
            if not self._setup_done:  # set it up, one time only, but on every click
                tmpangle = (
                    aim_angle
                    if aim_angle is not None
                    else find_angle(man.pos, display.real_pos(input_state.mouse_pos))
                )
                steps = int(70 * man.scale / 32)
                if steps > 0 and aim_angle is None:
                    hookfire.play(0)
                hit, hit_point, _, _ = Beam.raycast(
                    man.pos, tmpangle, steps, ignore=man
                )
                if hit_point is not None:
                    man._cross.pos.update(hit_point)
                if hit is not None:
                    self._is_hooked = True
                    man._cross._hooked_object = hit  # this is useful is the object moves, so the hook can stay stuck to the relative part
                    man._cross._relative = man._cross.pos - hit.pos
                    man._cross.pos.update(
                        man._cross._relative + man._cross._hooked_object.pos
                    )
                elif steps > 0:
                    self._is_hooked = False

                self._setup_done = True  # so we dont redo the setup
            if (
                self._is_hooked and self._elapsed >= self._duration
            ):  # check this every click, every fraction of hold, but only act on good clikcs
                man._cross.pos.update(
                    man._cross._relative + man._cross._hooked_object.pos
                )  # in case hookedobject has moved
                self._distance = distance(man.pos, man._cross.pos)
                man._force.y += (
                    0.4 * self._distance * math.cos(self._angle) * (man.scale / 100)
                )  # not perfect, should be hookdistance-man.width. ie hook from closest side of man, not from center

                man._force.x += (
                    0.4 * self._distance * math.sin(self._angle) * (man.scale / 100)
                )
        else:  # ie stopped pressing button3
            if self._setup_done:
                hookfire.stop()
            self._setup_done = False  # so allow to go back into the setup
            self._elapsed = 0.0

    def _apply_forces(self) -> None:
        player = self.parent
        if (
            player in world.players
            and player in world.solids
            and self._is_hooked
            and self._pressing_button3
            and self._elapsed >= self._duration
        ):
            for home_player in world.man_and_bots:
                if (
                    home_player is not player  # so you dont hook yourself
                    and home_player.rect.collidepoint(
                        *display.scr_pos(player._cross.pos)
                    )
                ):
                    self._distance = distance(player._cross.pos, player.pos)
                    home_player._force.y -= (
                        0.4
                        * self._distance
                        * math.cos(self._angle)
                        * (player.scale / 100)
                        / (home_player.scale / 100)
                    )
                    home_player._force.x -= (
                        0.4
                        * self._distance
                        * math.sin(self._angle)
                        * (player.scale / 100)
                        / (home_player.scale / 100)
                    )

    def update(self, dt: float) -> None:
        self._apply_forces()
        if (
            self._is_hooked or self._elapsed < self._duration
        ) and self._pressing_button3:
            self._update_beam_geometry(self.parent.pos, self.parent._cross.pos)

            try:  # crash if too big
                self._otherscale = 600 / (self.scale - 1) + 1
            except ZeroDivisionError:
                self._otherscale = 600

            if self._elapsed < self._duration:
                self._elapsed = min(self._duration, self._elapsed + dt)
            if self._elapsed >= self._duration:
                if self._hit_count == 1:
                    hookfire.stop()
                    hookhit.play(distance(self.pos, world.man.pos))
                    self._hit_count = 2
                if self._hit_count == 0:
                    self._hit_count = 1
        else:
            self._reset_beam()

    def _reset_beam(self) -> None:
        self._hit_count = 0
        super()._reset_beam()

    def _beam_width(self) -> int:
        try:
            return int(
                math.fabs(
                    int(
                        self._otherscale
                        * (self.parent.scale * 5 / self.parent.orig_size.y)
                    )
                    + 1
                )
            )
        except (ValueError, OverflowError):
            return 50
