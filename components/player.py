from __future__ import annotations

import random
from typing import TYPE_CHECKING, Any

import config
from runtime import runtime
from sound import Sound
from world import world
from .cross import Cross
from .flag import Flag
from .gun import Gun
from .hook import Hook
from .rgb_color import RGBColor
from .transformable import Transformable
from .weapon_loadout import WeaponLoadout

if TYPE_CHECKING:
    from .base import Base


class Player(Transformable):
    """Shared base for local and remote players: equipment, weapon loadout, sprite lists, and color."""

    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self.scale = config.DEFAULT_PLAYER_SCALE
        self._gun: Gun | None = None
        self._projectile: Any = None
        self.clone: Any = None
        self.hook: Hook | None = None
        self._cross: Cross | None = None
        self._flag: Flag | None = None
        self._position = 0
        self._random = random.random()
        self._last_health: float = 1
        self._score = 0
        self._scroll = 0
        self._loadout = WeaponLoadout()
        self._sound = Sound("sample.wav", parent=self, load_array=True)

    def _set_hook(self) -> None:
        self.hook = Hook("hook.png")
        self.hook.parent = self

    def _set_cross(self) -> None:
        self._cross = Cross("cross.png")
        self._cross.parent = self

    def _set_flag(self, image: str) -> None:
        self._flag = Flag(image, image[:-4] + "variable.png")
        self._flag.parent = self

    def reset_default_weapon(self) -> None:
        self._loadout.reset_default(self)

    def setup_equipment(self) -> None:
        self.clone = self._loadout.setup(self)
        self._set_hook()  # needed for other thread#for bots to have
        self._set_flag("flag.png")  # just want the network version of this for the bot
        self._set_cross()  # for the purposes of hooking, everything needs a cross
        self.reset_default_weapon()

    def select_weapon(self, new_scroll: int) -> None:
        self._loadout.select(self, new_scroll)

    def sprites_to_draw(self, include_hook: bool = True) -> list[Base]:
        sprites: list[Any] = [self._flag]
        if include_hook:
            sprites.append(self.hook)
        for gun_index, slot in enumerate(self._loadout.slots):
            if gun_index != 4:  # remove the clone
                sprites.extend(slot.projectiles)  # ie the bullets
        sprites.append(self._loadout.slot_for(self._scroll).gun)
        sprites.append(self)
        return sprites

    def sprites_to_update(self, include_hook: bool = True) -> list[Base]:
        sprites: list[Any] = [self, self._flag]
        if include_hook:
            sprites.extend([self.hook, self._cross])
        for slot in self._loadout.slots:
            sprites.append(slot.gun)  # ie the guns
        for slot in self._loadout.slots:
            sprites.extend(slot.projectiles)  # ie the bullets
        return sprites

    def _update_color(self) -> None:
        try:  # otherwise it is a race condition between the two threads
            color_tmp_calc = (
                self._position / runtime.number_of_players * 0.8 + 0.2
            )  ##scale 0.2 to 1
        except (AttributeError, ZeroDivisionError):
            if self in world.clones:
                color_tmp_calc = 0  # black
            else:
                color_tmp_calc = 1  # ie full color

        self._color = RGBColor.from_hsv(self._random, self._last_health, color_tmp_calc)
