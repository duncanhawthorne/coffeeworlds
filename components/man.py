from __future__ import annotations

import random
from typing import Any

import pygame
from pygame import Vector2

from game_state import runtime, world
from sound import pistolhit
from utils import load_image

from .base import Base, RGBColor
from .bullet import Bullet
from .cross import Cross
from .flag import Flag
from .gun import Gun
from .hook import Hook


class Man(Base):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.gun: Gun | None = None
        self.gun0: Gun | None = None
        self.gun1: Gun | None = None
        self.gun2: Gun | None = None
        self.gun3: Gun | None = None
        self.gun4: Gun | None = None
        self.b: Any = None
        self.clone: Any = None
        self.hook: Hook | None = None
        self.cross: Cross | None = None
        self.flag: Flag | None = None
        self.colortmpcalc = 1.0
        self.position = 0
        self.random = random.random()
        self.lasthealth: float = 1
        self.score = 0
        self.hookhitcount = 0
        self.flagbag: list[Any] = []
        self.capturedlist: list[str | int] = []
        self.captured = False
        self.returned = False
        self.scroll = 0
        self.lastscroll = 0
        self.state = 0
        self.gunlist: list[list[Any]] = []
        self.originallist: list[pygame.Surface] = []

    def set_multi_bullet(self, image: str) -> None:
        for i in range(4):
            self.gunlist[0][1].append(Bullet(image))

            self.gunlist[0][1][i].image2, self.gunlist[0][1][i].rect2 = load_image(
                image[0:-4] + "variable.png", None
            )
            self.gunlist[0][1][i].original2, self.gunlist[0][1][i].rect2 = load_image(
                image[0:-4] + "variable.png", None
            )
            self.gunlist[0][1][i].parent = self
            self.gunlist[0][1][i].explode = pistolhit
            self.gunlist[0][1][i].title = "bullet"

    def _create_gun(
        self, image: str, number: int, title: str | None = "gun"
    ) -> Gun:
        gun = Gun(image)
        gun.image2, gun.rect2 = load_image(image[0:-4] + "variable.png", None)
        gun.original2, gun.rect2 = load_image(image[0:-4] + "variable.png", None)
        self.originallist.append(gun.original2)
        gun.parent = self
        if title is not None:
            gun.title = title
        gun.gunnumber = number
        return gun

    def set_gun_0(self, image: str) -> None:
        self.gun0 = self._create_gun(image, 0)
        self.gunlist.append([self.gun0, []])
        self.set_multi_bullet("bullet0.png")

    def set_gun_1(self, image: str) -> None:
        self.gun1 = self._create_gun(image, 1)
        self.gun1.set_bullet("bullet1.png")
        self.gunlist.append([self.gun1, [self.gun1.b]])

    def set_gun_2(self, image: str) -> None:
        self.gun2 = self._create_gun(image, 2, title=None)
        self.gun2.set_laser()
        self.gun2.laser0.lasercross = Vector2()
        self.gun2.laser1.lasercross = Vector2()
        self.gun2.laser0.lasercount = 0
        self.gun2.laser1.lasercount = 1
        self.gunlist.append([self.gun2, [self.gun2.laser0, self.gun2.laser1]])

    def set_gun_3(self, image: str) -> None:
        self.gun3 = self._create_gun(image, 3, title=None)
        self.gun3.flamecross = Vector2()
        self.gun3.set_flame()
        self.gun3.b = self.gun3.flame
        self.gun3.flame.weregoing = False
        self.gunlist.append([self.gun3, [self.gun3.flame]])

    def set_gun_4(self, image: str) -> None:
        from components.bot import Bot

        self.gun4 = self._create_gun(image, 4)

        self.clone = Bot("mantransparent.png")
        self.clone.scale = 50
        self.clone.name = "clone"
        self.clone.clonecount = 0
        self.clone.parent = self

        self.gun4.clone = self.clone
        self.gun4.clone.set_hook()
        self.gun4.clone.set_cross()

        world.clones.append(self.gun4.clone)

        self.gunlist.append(
            [self.gun4, [self.gun4.clone, self.gun4.clone.hook, self.gun4.clone.cross]]
        )

    def set_hook(self) -> None:
        self.hook = Hook("hook.png")
        self.hook.parent = self
        self.hook.title = "hook"

    def set_cross(self) -> None:
        self.cross = Cross("cross.png")
        self.cross.parent = self
        self.cross.title = "cross"

    def set_flag(self, image: str) -> None:
        self.flag = Flag(image)
        self.flag.image2, self.flag.rect2 = load_image(
            image[0:-4] + "variable.png", None
        )
        self.flag.original2, self.flag.rect2 = load_image(
            image[0:-4] + "variable.png", None
        )
        self.flag.parent = self
        self.flag.title = "flag"

    def updatecolor(self) -> None:
        try:  # otherwise it is a race condition between the two threads
            self.colortmpcalc = (
                self.position / runtime.number_of_players * 0.8 + 0.2
            )  ##scale 0.2 to 1
        except (AttributeError, ZeroDivisionError):
            if self in world.clones:
                self.colortmpcalc = 0  # black
            else:
                self.colortmpcalc = 1  # ie full color

        self.color = RGBColor.from_hsv(
            self.random, self.lasthealth, self.colortmpcalc
        )
