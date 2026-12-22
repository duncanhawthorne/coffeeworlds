import math
from typing import Any

from game_state import world
from sound import hookfire, hookhit
from utils import distance, scr_pos

from .beam import Beam


class Hook(Beam):
    def __init__(
        self, image_path: Any = 0, secondary_image_path: Any = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self.distance = 0.0
        self.pressing_button3 = False
        self._otherscale = 0.0

    def _apply_forces(self) -> None:
        player = self.parent
        if (
            player in world.players
            and player in world.grounds
            and self.were_going
            and self.pressing_button3
            and self.frame_count == self.max_frame
        ):
            for home_player in world.home:
                if (
                    home_player is not player  # so you dont hook yourself
                    and home_player.rect.collidepoint(*scr_pos(player.cross.pos))
                ):
                    self.distance = distance(player.cross.pos, player.pos)
                    home_player.force.y -= (
                        0.4
                        * self.distance
                        * math.cos(self.angle)
                        * (player.scale / 100)
                        / (home_player.scale / 100)
                    )
                    home_player.force.x -= (
                        0.4
                        * self.distance
                        * math.sin(self.angle)
                        * (player.scale / 100)
                        / (home_player.scale / 100)
                    )

    def update(self) -> None:
        self._apply_forces()
        if (
            self.were_going or self.frame_count < self.max_frame
        ) and self.pressing_button3:
            self._update_beam_geometry(self.parent.pos, self.parent.cross.pos)

            try:  # crash if too big
                self._otherscale = 600 / (self.scale - 1) + 1
            except ZeroDivisionError:
                self._otherscale = 600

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
                        self._otherscale
                        * (self.parent.scale * 5 / self.parent.orig_size.y)
                    )
                    + 1
                )
            )
        except (ValueError, OverflowError):
            return 50
