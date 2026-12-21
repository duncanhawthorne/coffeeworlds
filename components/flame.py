import math
from typing import Any

import pygame
from pygame import Vector2

from game_state import input_state, runtime, world
from sound import saber
from utils import distance, find_angle, is_black, scr_pos

from .base import Base


class Flame(Base):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.pressingbutton1 = False
        self.end = Vector2(0, 0)

    def update(self) -> None:
        if self.on:
            self.weregoing = True

            self.pressingbutton1 = True
        else:
            self.pressingbutton1 = False
            self.weregoing = False
            self.framecount = 1
        # saber.stop()

        if (
            self.weregoing
            or (not self.weregoing and self.framecount < self.maxframe)
        ) and self.pressingbutton1:
            if runtime.while_count % 5 == 0:
                saber.play(distance(input_state.focused.pos, self.pos))

            tmpangle = (
                math.pi + self.parent.gun3.angle
            )  # find_angle(man.x, man.y, *real_pos(mpx, mpy))#*to turn into tuple
            for i in range(int(70 * self.parent.scale / 32 * world.master_scale / 2)):
                self.parent.gun3.flamecross.update(
                    self.parent.pos.x + math.sin(tmpangle) * i * 5,
                    self.parent.pos.y + math.cos(tmpangle) * i * 5,
                )

                if is_black(scr_pos(self.parent.gun3.flamecross)):
                    # saberhit.play(distance(focused,self))#doesnt work nicely fixme
                    break

            self.scale *= world.master_scale

            self.firingstate = True
            self.end = self.parent.pos + (self.framecount / self.maxframe) * (
                self.parent.gun3.flamecross - self.parent.pos
            )

            self.pos.update((self.end + self.parent.pos) / 2)
            self.scale = distance(self.end, self.parent.pos)
            self.angle = find_angle(
                self.parent.pos, self.end
            )  # same as if used cross coordinates

            if self.framecount < self.maxframe:
                self.framecount += 1
            else:
                input_state.hitter = self.parent
                is_black(
                    scr_pos(self.end)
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

                self.image.fill(self.parent.color, None)
                self.image = pygame.transform.rotate(
                    self.image, math.degrees(self.angle)
                )

            self.rect = self.image.get_rect()
            self.rect.center = scr_pos(self.pos)

            self.scale /= world.master_scale

        else:
            self.parent.hookhitcount = 0
            self.firingstate = False
            self.pos.update(self.parent.pos)  # ie inside the parent
            self.image = pygame.transform.scale(self.original, (0, 0))  # ie disappear
            self.rect = self.image.get_rect()
            self.rect.center = scr_pos(self.pos)
