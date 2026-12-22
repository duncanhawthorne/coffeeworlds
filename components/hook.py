import math
from typing import Any

import pygame
from pygame import Vector2

from game_state import world
from sound import hookfire, hookhit
from utils import distance, find_angle, scr_pos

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
            self.scale *= world.master_scale

            self._update_beam_geometry(self.parent.pos, self.parent.cross.pos)

            try:  # crash if too big
                self.otherscale = 600 / (self.scale - 1) + 1
            except ZeroDivisionError:
                self.otherscale = 600

            if self.redraw():
                self.image = self.original
                try:
                    self.image = pygame.transform.scale(
                        self.image,
                        (
                            int(
                                math.fabs(
                                    int(
                                        self.otherscale
                                        * (
                                            self.parent.scale
                                            * 5
                                            * world.master_scale
                                            / self.parent.orig_size.y
                                        )
                                    )
                                    + 1
                                )
                            ),
                            int(math.fabs(self.scale)),
                        ),
                    )

                except (pygame.error, ValueError, OverflowError):
                    self.image = pygame.transform.scale(
                        self.image, (50, math.fabs(self.scale))
                    )  # pygame crash if you scale too big

                self.image.fill(self.parent.color, None)
                self.image = pygame.transform.rotate(
                    self.image, math.degrees(self.angle)
                )

            self.rect = self.image.get_rect()
            self.rect.center = scr_pos(self.pos)
            if self.frame_count < self.max_frame:
                self.frame_count += 1
            if self.frame_count == self.max_frame:
                if self.parent.hook_hit_count == 1:
                    hookfire.stop()
                    hookhit.play(distance(self.pos, world.man.pos))
                    self.parent.hook_hit_count = 2
                if self.parent.hook_hit_count == 0:
                    self.parent.hook_hit_count = 1

            self.scale /= world.master_scale

        else:
            self._reset_beam()
