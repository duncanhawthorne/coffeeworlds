from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any

import pygame
from pygame import Vector2

from game_state import runtime, world
from sound import Sound, hitwall, pistolhit
from utils import distance

from .base import Base, RGBColor
from .bullet import Bullet
from .cross import Cross
from .flag import Flag
from .gun import Gun
from .hook import Hook


@dataclass
class WeaponSlot:
    gun: Gun
    projectiles: list[Any]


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
        self._color_tmp_calc = 1.0
        self.position = 0
        self.random = random.random()
        self.last_health: float = 1
        self.score = 0
        self.hook_hit_count = 0
        self.flag_bag: list[Any] = []
        self.captured_list: list[str | int] = []
        self.captured = False
        self.returned = False
        self.scroll = 0
        self.last_scroll = 0
        self.state = 0
        self.gun_list: list[WeaponSlot] = []
        self.original_list: list[pygame.Surface] = []
        self.sound = Sound("sample.wav", parent=self, load_array=True)

    def set_multi_bullet(self, image: str) -> None:
        variable_image = image[:-4] + "variable.png"
        for i in range(4):
            bullet = Bullet(image, variable_image)
            bullet.parent = self
            bullet.explode = pistolhit
            bullet.title = "bullet"
            self.gun_list[0].projectiles.append(bullet)

    def _create_gun(
        self, image: str, number: int, title: str | None = "gun"
    ) -> Gun:
        gun = Gun(image, image[:-4] + "variable.png")
        self.original_list.append(gun.original2)
        gun.parent = self
        if title is not None:
            gun.title = title
        gun.gun_number = number
        return gun

    def set_gun_0(self, image: str) -> None:
        self.gun0 = self._create_gun(image, 0)
        self.gun_list.append(WeaponSlot(self.gun0, []))
        self.set_multi_bullet("bullet0.png")

    def set_gun_1(self, image: str) -> None:
        self.gun1 = self._create_gun(image, 1)
        self.gun1.set_bullet("bullet1.png")
        self.gun_list.append(WeaponSlot(self.gun1, [self.gun1.b]))

    def set_gun_2(self, image: str) -> None:
        self.gun2 = self._create_gun(image, 2, title=None)
        self.gun2.set_laser()
        self.gun2.laser0.laser_cross = Vector2()
        self.gun2.laser1.laser_cross = Vector2()
        self.gun2.laser0.laser_count = 0
        self.gun2.laser1.laser_count = 1
        self.gun_list.append(WeaponSlot(self.gun2, [self.gun2.laser0, self.gun2.laser1]))

    def set_gun_3(self, image: str) -> None:
        self.gun3 = self._create_gun(image, 3, title=None)
        self.gun3.flame_cross = Vector2()
        self.gun3.set_flame()
        self.gun3.b = self.gun3.flame
        self.gun3.flame.were_going = False
        self.gun_list.append(WeaponSlot(self.gun3, [self.gun3.flame]))

    def set_gun_4(self, image: str) -> None:
        from components.bot import Bot

        self.gun4 = self._create_gun(image, 4)

        self.clone = Bot("mantransparent.png")
        self.clone.scale = 50
        self.clone.name = "clone"
        self.clone.clone_count = 0
        self.clone.parent = self

        self.gun4.clone = self.clone
        self.gun4.clone.set_hook()
        self.gun4.clone.set_cross()

        world.clones.append(self.gun4.clone)

        self.gun_list.append(
            WeaponSlot(
                self.gun4, [self.gun4.clone, self.gun4.clone.hook, self.gun4.clone.cross]
            )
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
        self.flag = Flag(image, image[:-4] + "variable.png")
        self.flag.parent = self
        self.flag.title = "flag"

    def updatecolor(self) -> None:
        try:  # otherwise it is a race condition between the two threads
            self._color_tmp_calc = (
                self.position / runtime.number_of_players * 0.8 + 0.2
            )  ##scale 0.2 to 1
        except (AttributeError, ZeroDivisionError):
            if self in world.clones:
                self._color_tmp_calc = 0  # black
            else:
                self._color_tmp_calc = 1  # ie full color

        self.color = RGBColor.from_hsv(
            self.random, self.last_health, self._color_tmp_calc
        )

    def _pre_physics(self) -> None:
        if self in world.home and not self in world.clones:
            for opponent in world.players:
                if opponent in world.grounds or opponent in world.bots:
                    if (
                        (opponent is not self) and opponent.name != self.name
                    ):  # so bot  cant pick up network image of self
                        if not opponent.flag.flag_taken:  # grab a flag
                            if (
                                distance(opponent.flag.pos, self.pos)
                                < self.scale / 1 + opponent.flag.height() / 2
                            ):
                                self.flag_bag.append(opponent.flag)
                                self.captured_list.append(opponent.name)

            if (
                distance(self.init, self.pos) < self.scale / 1 + self.flag.height() / 2
            ):  # bring it home
                if self.flag.pos == self.init:
                    self.captured = True
                # if len(self.flag_bag) != 0:
                # 	returnedflag.play(distance(self, focused))
            if distance(self.pos, self.flag.pos) < self.scale / 2:  # return your own flag
                if self.flag.pos != self.init:
                    if not self.flag.flag_taken:
                        self.returned = True

    def _should_collide(self) -> bool:
        return self is world.man or self in world.bots or self in world.clones

    def _post_grow(self) -> None:
        if self is world.man:  # opponents dont use this routine :(
            self._squish_sound_count = int(self.hit_sides.any_new_hit(self.last_hit_sides))
            if self._squish_sound_count == 1:
                hitwall.play(0)

    def _prepare_redraw_image(self) -> None:
        if self in world.home and not self in world.clones:
            pygame.draw.circle(
                self.image,
                self.color,
                (int(self.orig_size.x / 2), int(self.orig_size.y / 2)),
                int(self.orig_size.x * 0.4 + 1),
                0,
            )  # could draw this circle onto a blank surface and then render that at subpixel places
