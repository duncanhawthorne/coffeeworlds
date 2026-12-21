import math

import pygame
from pygame import Vector2

from game_state import world
from sound import hookfire, hookhit
from utils import distance, find_angle, scr_pos

from .base import Base


class Hook(Base):
    def update(self) -> None:
        if (
            self.weregoing == 1
            or (self.weregoing == 0 and self.framecount < self.maxframe)
        ) and self.pressingbutton3 == 1:
            self.scale *= world.master_scale

            self.firingstate = 1
            self.endx = self.parent.pos.x + (self.framecount / self.maxframe) * (
                self.parent.cross.pos.x - self.parent.pos.x
            )
            self.endy = self.parent.pos.y + (self.framecount / self.maxframe) * (
                self.parent.cross.pos.y - self.parent.pos.y
            )

            self.pos.update(
                (self.endx + self.parent.pos.x) / 2,
                (self.endy + self.parent.pos.y) / 2,
            )
            end_pos = Vector2(self.endx, self.endy)
            self.scale = distance(end_pos, self.parent.pos)
            # print self.scale
            self.angle = find_angle(
                self.parent.pos, end_pos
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
                                            / self.parent.origheight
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

                self.image.fill(
                    (self.parent.rcolor, self.parent.gcolor, self.parent.bcolor), None
                )
                self.image = pygame.transform.rotate(
                    self.image, math.degrees(self.angle)
                )

            self.rect = self.image.get_rect()
            self.rect.center = scr_pos(self.pos.x, self.pos.y)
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
            self.firingstate = 0
            self.pos.update(self.parent.pos)  # ie inside the parent
            self.image = pygame.transform.scale(self.original, (0, 0))  # ie disappear
            self.rect = self.image.get_rect()
            self.rect.center = scr_pos(self.pos.x, self.pos.y)
