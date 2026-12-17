from __future__ import division, absolute_import, print_function

import math

import pygame
from six.moves import input
from six.moves import range

from game_state import input_state, runtime, world
from sound import saber
from utils import distance, distance_2, find_angle, is_black, scr_pos
from .base import Base


class Flame(Base):
    def update(self):
        if self.on == 1:
            self.weregoing = 1

            self.pressingbutton1 = 1
        else:
            self.pressingbutton1 = 0
            self.weregoing = 0
            self.framecount = 1
        # saber.stop()

        if (
            self.weregoing == 1
            or (self.weregoing == 0 and self.framecount < self.maxframe)
        ) and self.pressingbutton1 == 1:
            if runtime.while_count % 5 == 0:
                saber.play(distance(input_state.focused, self))

            tmpangle = (
                math.pi + self.parent.gun3.angle
            )  # find_angle(man.x, man.y, *real_pos(mpx, mpy))#*to turn into tuple
            for i in range(
                0, int(70 * self.parent.scale / 32 * world.master_scale / 2)
            ):

                self.parent.gun3.flamecross.x, self.parent.gun3.flamecross.y = (
                    self.parent.x + math.sin(tmpangle) * i * 5,
                    self.parent.y + math.cos(tmpangle) * i * 5,
                )

                if is_black(
                    *scr_pos(
                        self.parent.x + math.sin(tmpangle) * i * 5,
                        self.parent.y + math.cos(tmpangle) * i * 5,
                    )
                ):
                    # saberhit.play(distance(focused,self))#doesnt work nicely fixme
                    break

            self.scale *= world.master_scale

            self.firingstate = 1
            self.endx = self.parent.x + (self.framecount / self.maxframe) * (
                self.parent.gun3.flamecross.x - self.parent.x
            )
            self.endy = self.parent.y + (self.framecount / self.maxframe) * (
                self.parent.gun3.flamecross.y - self.parent.y
            )

            self.x = (self.endx + self.parent.x) / 2
            self.y = (self.endy + self.parent.y) / 2
            self.scale = distance_2(self.endx, self.endy, self.parent.x, self.parent.y)
            self.angle = find_angle(
                self.parent.x, self.parent.y, self.endx, self.endy
            )  # same as if used cross coordinates

            if self.framecount < self.maxframe:
                self.framecount += 1
            else:
                input_state.hitter = self.parent
                is_black(
                    *scr_pos(self.endx, self.endy)
                )  # should be true#just here to get isblackobject output
                if (
                    input_state.is_black_object in world.bots
                    or input_state.is_black_object in world.opponents
                ):
                    if (
                        not [input_state.is_black_object, self.parent]
                        in world.list_of_deaths
                    ):  # only add new deaths.
                        world.list_of_deaths.append(
                            [input_state.is_black_object, self.parent]
                        )

            if self.redraw():
                self.image = self.original
                self.image = pygame.transform.scale(
                    self.image,
                    (int(self.parent.scale / 6 * 1.5), int(math.fabs(self.scale))),
                )

                self.image.fill(
                    (self.parent.rcolor, self.parent.gcolor, self.parent.bcolor), None
                )
                self.image = pygame.transform.rotate(
                    self.image, math.degrees(self.angle)
                )

            self.rect = self.image.get_rect()
            self.rect.center = scr_pos(self.x, self.y)

            self.scale /= world.master_scale

        else:
            self.parent.hookhitcount = 0
            self.firingstate = 0
            self.x = self.parent.x
            self.y = self.parent.y  # ie inside the parent
            self.image = pygame.transform.scale(self.original, (0, 0))  # ie disappear
            self.rect = self.image.get_rect()
            self.rect.center = scr_pos(self.x, self.y)
