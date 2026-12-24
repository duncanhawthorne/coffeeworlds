from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from sound import fire, pistolfire, pistolhit
from world import world

from .bullet import Bullet
from .gun import Gun
from .weapon_slot import WeaponSlot

if TYPE_CHECKING:
    from .bot import Bot
    from .flame import Flame
    from .laser import Laser
    from .man import Man


class WeaponLoadout:
    def __init__(self) -> None:
        self.slots: list[WeaponSlot] = []
        self.originals: list[pygame.Surface] = []

    def _create_gun(self, owner: Man, image: str, number: int) -> Gun:
        gun = Gun(image, image[:-4] + "variable.png")
        self.originals.append(gun._secondary_original)
        gun.parent = owner
        gun._gun_number = number
        return gun

    def _set_multi_bullet(self, owner: Man, image: str) -> None:
        variable_image = image[:-4] + "variable.png"
        for _ in range(4):
            bullet = Bullet(image, variable_image)
            bullet.parent = owner
            bullet._explode = pistolhit
            self.slots[0].projectiles.append(bullet)

    def setup(self, owner: Man) -> Bot:
        from .bot import Bot

        gun0 = self._create_gun(owner, "gun0.png", 0)
        self.slots.append(WeaponSlot(gun0, []))
        self._set_multi_bullet(owner, "bullet0.png")

        gun1 = self._create_gun(owner, "gun1.png", 1)
        gun1.set_bullet("bullet1.png")
        self.slots.append(WeaponSlot(gun1, [gun1._projectile]))

        gun2 = self._create_gun(owner, "gun2.png", 2)
        gun2.set_laser()
        gun2._laser1._laser_count = 1
        self.slots.append(WeaponSlot(gun2, [gun2._laser0, gun2._laser1]))

        gun3 = self._create_gun(owner, "gun3.png", 3)
        gun3.set_flame()
        gun3._projectile = gun3._flame
        self.slots.append(WeaponSlot(gun3, [gun3._flame]))

        gun4 = self._create_gun(owner, "gun4.png", 4)
        clone = Bot("mantransparent.png")
        clone.scale = 50
        clone.name = "clone"
        clone.parent = owner
        clone._set_hook()
        clone._set_cross()
        world.clones.append(clone)
        self.slots.append(WeaponSlot(gun4, [clone, clone.hook, clone._cross]))
        return clone

    def slot_for(self, scroll: int) -> WeaponSlot:
        return self.slots[scroll % len(self.slots)]

    def reset_default(self, owner: Man) -> None:
        owner._gun = self.slots[0].gun
        owner._projectile = self.slots[0].projectiles[0]

    def reset_projectiles(self) -> None:
        if len(self.slots) > 0:
            for itemtmp in self.slots[0].projectiles:
                itemtmp._has_hit = True
                itemtmp._explode_count = 1
        if len(self.slots) > 1:
            self.slots[1].gun._projectile._has_hit = True
            self.slots[1].gun._projectile._explode_count = 1

    def select(self, owner: Man, new_scroll: int) -> None:
        self.stop_firing()
        prev_slot = self.slot_for(owner._scroll)
        owner._scroll = new_scroll
        slot = self.slot_for(owner._scroll)
        owner._gun = slot.gun
        owner._projectile = slot.projectiles[0]
        world.draw_list[world.draw_list.index(prev_slot.gun)] = slot.gun

    def fire(self, owner: Man) -> None:
        weapon_index = owner._scroll % len(self.slots)
        if weapon_index == 0:
            for itemtmp in self.slots[0].projectiles:
                owner._projectile = itemtmp
                if owner._projectile._has_hit:  # make sure in sync
                    owner.fire_bullet(500, False, pistolfire)
                    break
        elif weapon_index == 1:
            owner._projectile = self.slots[1].projectiles[0]
            if owner._projectile._has_hit:  # make sure in sync
                owner.fire_bullet(200, True, fire)
        elif weapon_index == 2:
            self.slots[2].gun._laser0._on = True
        elif weapon_index == 3:
            self.slots[3].gun._flame._on = True
        elif weapon_index == 4:
            owner._spawn_clone()

    def stop_firing(self) -> None:
        self.slots[2].gun._laser0._on = False
        self.slots[3].gun._flame._on = False

    @property
    def laser0(self) -> Laser:
        return self.slots[2].gun._laser0

    @property
    def laser1(self) -> Laser:
        return self.slots[2].gun._laser1

    @property
    def flame(self) -> Flame:
        return self.slots[3].gun._flame

    @property
    def flame_gun(self) -> Gun:
        return self.slots[3].gun
