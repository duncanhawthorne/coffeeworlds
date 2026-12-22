import math
from typing import Any

import pygame
from pygame import Vector2

from game_state import world
from sound import hookfire, hookhit
from utils import distance, find_angle, scr_pos

from .base import Base


class Hook(Base):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.end = Vector2(0, 0)
        self.distance = 0.0
        self.pressingbutton3 = False

    def update(self) -> None:
        if (
            self.weregoing
            or (not self.weregoing and self.framecount < self.maxframe)
        ) and self.pressingbutton3:
            self.scale *= world.master_scale

            self.firingstate = True
            self.end = self.parent.pos + (self.framecount / self.maxframe) * (
                self.parent.cross.pos - self.parent.pos
            )

            self.pos.update((self.end + self.parent.pos) / 2)
            self.scale = distance(self.end, self.parent.pos)
            # print self.scale
            self.angle = find_angle(
                self.parent.pos, self.end
            )  # same as if used cross coordinates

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
            if self.framecount < self.maxframe:
                self.framecount += 1
            if self.framecount == self.maxframe:
                if self.parent.hookhitcount == 1:
                    hookfire.stop()
                    hookhit.play(distance(self.pos, world.man.pos))
                    self.parent.hookhitcount = 2
                if self.parent.hookhitcount == 0:
                    self.parent.hookhitcount = 1

            self.scale /= world.master_scale

        else:
            self.parent.hookhitcount = 0
            self.firingstate = False
            self.pos.update(self.parent.pos)  # ie inside the parent
            self.image = pygame.transform.scale(self.original, (0, 0))  # ie disappear
            self.rect = self.image.get_rect()
            self.rect.center = scr_pos(self.pos)
