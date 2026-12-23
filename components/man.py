from __future__ import annotations

import math
import pygame
import random
from collections.abc import Callable
from dataclasses import dataclass
from pygame import Vector2
from typing import Any

import config
from display import display
from runtime import runtime
from input_handler import input_state
from world import world
from protocol import (
    ANGLE,
    BULLET,
    CLONE,
    CLONE_HOOK,
    CLONE_SCALE,
    CLONE_STATE,
    EXPLOSIVE,
    FLAG,
    FLAME,
    GUN,
    HEALTH,
    HOOK,
    LASER,
    MAN,
    NAME,
    POSITION,
    SCALE,
    SCORE,
    VELOCITY,
)
from sound import (
    Sound,
    clone,
    explode,
    fire,
    gotlife,
    hitwall,
    injure,
    jump,
    pistolfire,
    pistolhit,
    play_size_change_sample,
    play_tone,
    stop_tone,
)
from utils import distance, score_rank
from .base import Base
from .bullet import Bullet
from .cross import Cross
from .flag import Flag
from .gun import Gun
from .hook import Hook
from .rgb_color import RGBColor


@dataclass
class WeaponSlot:
    gun: Gun
    projectiles: list[Any]


class Man(Base):
    def __init__(
        self, image_path: str | int = 0, secondary_image_path: str | None = None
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
        self._flag_bag: list[Any] = []
        self._captured_list: list[str | int] = []
        self._captured = False
        self._returned = False
        self._scroll = 0
        self._state = 0
        self._jump_count = 0
        self._modified_scale = 0
        self.spawn_pos = Vector2(0, 0)
        self._gun_list: list[WeaponSlot] = []
        self._original_list: list[pygame.Surface] = []
        self._sound = Sound("sample.wav", parent=self, load_array=True)

    def _set_multi_bullet(self, image: str) -> None:
        variable_image = image[:-4] + "variable.png"
        for i in range(4):
            bullet = Bullet(image, variable_image)
            bullet.parent = self
            bullet._explode = pistolhit
            self._gun_list[0].projectiles.append(bullet)

    def _create_gun(self, image: str, number: int) -> Gun:
        gun = Gun(image, image[:-4] + "variable.png")
        self._original_list.append(gun._secondary_original)
        gun.parent = self
        gun._gun_number = number
        return gun

    def _setup_weapons(self) -> None:
        from components.bot import Bot

        gun0 = self._create_gun("gun0.png", 0)
        self._gun_list.append(WeaponSlot(gun0, []))
        self._set_multi_bullet("bullet0.png")

        gun1 = self._create_gun("gun1.png", 1)
        gun1.set_bullet("bullet1.png")
        self._gun_list.append(WeaponSlot(gun1, [gun1._projectile]))

        gun2 = self._create_gun("gun2.png", 2)
        gun2.set_laser()
        gun2._laser1._laser_count = 1
        self._gun_list.append(WeaponSlot(gun2, [gun2._laser0, gun2._laser1]))

        gun3 = self._create_gun("gun3.png", 3)
        gun3.set_flame()
        gun3._projectile = gun3._flame
        self._gun_list.append(WeaponSlot(gun3, [gun3._flame]))

        gun4 = self._create_gun("gun4.png", 4)
        self.clone = Bot("mantransparent.png")
        self.clone.scale = 50
        self.clone.name = "clone"
        self.clone.parent = self
        self.clone._set_hook()
        self.clone._set_cross()
        world.clones.append(self.clone)
        self._gun_list.append(
            WeaponSlot(gun4, [self.clone, self.clone.hook, self.clone._cross])
        )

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
        self._gun = self._gun_list[0].gun
        self._projectile = self._gun_list[0].projectiles[0]

    def setup_equipment(self) -> None:
        self._setup_weapons()
        self._set_hook()  # needed for other thread#for bots to have
        self._set_flag("flag.png")  # just want the network version of this for the bot
        self._set_cross()  # for the purposes of hooking, everything needs a cross
        self.reset_default_weapon()

    def select_weapon(self, new_scroll: int) -> None:
        prev_slot = self._gun_list[self._scroll % len(self._gun_list)]
        self._scroll = new_scroll
        slot = self._gun_list[self._scroll % len(self._gun_list)]
        self._gun = slot.gun
        self._projectile = slot.projectiles[0]
        world.draw_list[world.draw_list.index(prev_slot.gun)] = slot.gun

    def cycle_weapon(self, delta: int) -> None:
        self.select_weapon(self._scroll + delta)

    def fire_bullet(
        self, speed: float, explosive: bool, sound: Sound, sound_dist: float = 0
    ) -> None:
        self._projectile._explode_count = 0
        self._projectile._explosive = explosive
        sound.play(sound_dist)
        self._projectile._has_hit = False
        self._projectile._angle = self._gun._angle
        self._projectile.pos.update(int(self.pos.x), int(self.pos.y))
        self._projectile._vel_override.update(
            int(speed * -math.sin(self._gun._angle) * (self.scale / 100))
            + self.last.vel.x,
            int(speed * -math.cos(self._gun._angle) * (self.scale / 100))
            + self.last.vel.y,
        )
        self._projectile._modified.update(1, 1)

    def start_scaling(self, delta: float) -> None:
        if delta > 0 or self.scale > 5:
            self._scale_increment = delta
        self._modified_scale = 1

    def stop_scaling(self) -> None:
        self._scale_increment = 0
        self._modified_scale = 0

    def clamp_min_scale(self) -> None:
        if self.scale < 5:  # provides minimum scaling
            self._scale_increment = 0

    def apply_horizontal_force(self, direction: int) -> None:
        if direction * self._vel.x <= 10.0 * (self.scale / 100):
            self._force.x += direction * 200 * (self.scale / 100)
        else:  # maximum speed
            self._force.x += direction * 20 * (self.scale / 100)

    def jump(self) -> None:
        if self._jump_count == 0 or self._jump_count == 1:
            jump.play(0)
            self._modified.y = 1
            if self._vel.y >= 0:  # ie going down#to allow double jumping
                self._vel_override.y = -220 * (self.scale / 100)
            else:
                self._vel_override.y += -220 * (self.scale / 100)
            self._jump_count += 1

    def reset(self, on_flag_dropped: Callable[[Flag], None] | None = None) -> None:
        for flag in list(self._flag_bag):
            # print "flag dropped"
            self._flag_bag.remove(flag)
            if on_flag_dropped is not None:
                on_flag_dropped(flag)
        gotlife.play(0)
        self.pos.update(self.spawn_pos)
        self._vel_override.update(0, 0)
        self._modified.update(1, 1)
        self._projectile._modified.update(1, 1)

        for itemtmp in self._gun_list[0].projectiles:
            itemtmp._has_hit = True
        self._gun_list[1].gun._projectile._has_hit = True

        self.scale = 30
        self._hit_sides.reset()
        self.hook.stop_firing()
        self._jump_count = 0

        if display.blurring:
            display.blur = display.BLUR_REQUESTED

    def _spawn_clone(self) -> None:
        clone.play(0)
        world.cursor.parent = self.clone
        world.cursor.invalidate_render_cache()  # hack to make colors update
        world.draw_list.append(self.clone)
        world.draw_list.append(self.clone.hook)
        self.clone.pos.update(self.pos)
        self.clone.scale = self.scale
        self.clone._vel_override.update(0, 0)
        self.clone._modified.update(1, 1)
        self.clone._state = 1
        self.hook.detach()
        self._scale_increment = 0
        input_state.focused = self.clone

    def detonate_clone(self) -> None:
        world.cursor.parent = self
        world.cursor.invalidate_render_cache()  # hack to make colors update
        explode.play(0)
        self.clone._scale_increment = 0
        self.clone._state = 0

        self.clone.hook.detach()
        for playertmp in world.potential_opponents + world.man_and_bots:
            if (
                distance(playertmp.pos, self.clone.pos) <= 80
            ):  # so no advantage to scaling
                if (
                    not [playertmp, self] in world.list_of_deaths
                ):  # only add new deaths.
                    world.list_of_deaths.append([playertmp, self])
        world.draw_list.remove(self.clone)
        world.draw_list.remove(self.clone.hook)
        input_state.focused = self

    def fire_weapon(self) -> None:
        weapon_index = self._scroll % len(self._gun_list)
        if weapon_index == 0:
            for itemtmp in self._gun_list[0].projectiles:
                self._projectile = itemtmp
                if self._projectile._has_hit:  # make sure in sync
                    self.fire_bullet(500, False, pistolfire)
                    break
        elif weapon_index == 1:
            if self._projectile._has_hit:  # make sure in sync
                self.fire_bullet(200, True, fire)
        elif weapon_index == 2:
            self._gun_list[2].gun._laser0._on = True
        elif weapon_index == 3:
            self._gun_list[3].gun._flame._on = True
        elif weapon_index == 4:
            self._spawn_clone()

    def stop_firing_weapon(self) -> None:
        self._gun_list[3].gun._flame._on = False

    def to_sync_payload(self) -> dict[str, Any]:
        return {
            NAME: self.name,
            POSITION: {
                MAN: [int(self.pos.x), int(self.pos.y)],
                BULLET: [int(self._projectile.pos.x), int(self._projectile.pos.y)],
                HOOK: [int(self._cross.pos.x), int(self._cross.pos.y)],
                CLONE: [int(self.clone.pos.x), int(self.clone.pos.y)],
                CLONE_HOOK: [
                    int(self.clone._cross.pos.x),
                    int(self.clone._cross.pos.y),
                ],
            },
            SCALE: int(self.scale),
            CLONE_SCALE: int(self.clone.scale),
            VELOCITY: {
                MAN: [int(self.last.vel.x), int(self.last.vel.y)],
                BULLET: [
                    int(self._projectile.last.vel.x),
                    int(self._projectile.last.vel.y),
                ],
            },
            ANGLE: self._gun._angle,
            EXPLOSIVE: self._projectile._explosive,
            CLONE_STATE: self.clone._state,
            GUN: self._scroll,
            FLAME: self._gun_list[3].gun._flame._on,
            LASER: self._gun_list[2].gun._laser0._on,
            HOOK: self.hook._firing_state,
            CLONE_HOOK: self.clone.hook._firing_state,
        }

    def apply_server_state(
        self,
        player_data: dict[str, Any],
        scores: list[Any],
        on_flag_drop: Callable[[Any], None] | None = None,
        on_reset_health: Callable[[], None] | None = None,
    ) -> None:
        self._flag.sync_from_server(
            player_data[FLAG],
            [
                p
                for p in world.potential_opponents + world.bots + [world.man]
                if p is not self
            ],
        )

        if player_data[HEALTH] < self._last_health:
            self.invalidate_render_cache()  # little hack to make colors update
            injure.play(0)

            if display.blurring and self is world.man:
                display.blur = display.BLUR_REQUESTED

        self._last_health = player_data[HEALTH]
        self._score = player_data[SCORE]
        self._position = score_rank(self._score, scores)

        if player_data[HEALTH] == 0:  # ie dead
            if self is world.man:
                display.blur = display.BLUR_OFF  # hacky
            self._target_found = 0

            for flag in list(self._flag_bag):
                self._flag_bag.remove(flag)
                if on_flag_drop is not None:
                    on_flag_drop(flag)
            self.pos.update(self.spawn_pos)
            self._vel_override.update(0, 0)
            self._modified.update(1, 1)
            self._force.update(0, 0)
            self.hook.unlatch()
            self.scale = 30
            self._projectile._has_hit = True

            self.invalidate_render_cache()  # little hack to make colors update

            if on_reset_health is not None:
                on_reset_health()
            gotlife.play(distance(world.man.pos, self.pos))

    def drain_flag_events(self) -> tuple[list[Flag], bool, list[str | int]]:
        captured_flags: list[Any] = []
        if self._captured:
            amountcaptured = 0
            for flag in list(self._flag_bag):
                if amountcaptured == 0:
                    # returnedflag.play(distance(player, focused))#soudns awful
                    amountcaptured = 1
                self._flag_bag.remove(flag)
                captured_flags.append(flag)
            self._captured = False
        returned = self._returned
        if self._returned:
            self._returned = False
        taken_names = list(self._captured_list)
        for item in taken_names:
            self._captured_list.remove(item)
        return captured_flags, returned, taken_names

    def iter_held_flags(self) -> list[Flag]:
        return list(self._flag_bag)

    def sprites_to_draw(self, include_hook: bool = True) -> list[Base]:
        sprites: list[Any] = [self._flag]
        if include_hook:
            sprites.append(self.hook)
        for gun_index, slot in enumerate(self._gun_list):
            if gun_index != 4:  # remove the clone
                sprites.extend(slot.projectiles)  # ie the bullets
        sprites.append(self._gun_list[self._scroll % len(self._gun_list)].gun)
        sprites.append(self)
        return sprites

    def sprites_to_update(self, include_hook: bool = True) -> list[Base]:
        sprites: list[Any] = [self, self._flag]
        if include_hook:
            sprites.extend([self.hook, self._cross])
        for slot in self._gun_list:
            sprites.append(slot.gun)  # ie the guns
        for slot in self._gun_list:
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

    def _apply_forces(self) -> None:
        if self is world.man or self is world.man.clone:
            self._force.y += 22 * self.scale / 100  # gravity

    def _play_size_change_sound(self, scale_difference: float) -> None:
        if True:  # wasm branch
            if self._modified_scale == 1 and scale_difference != 0:
                play_tone(800 * (config.DEFAULT_PLAYER_SCALE / self.scale) ** 0.5)
            else:
                stop_tone()
            return

        try:
            if runtime.while_count % 2 == 0:  # and 1 == 2:
                if self._modified_scale == 1:
                    play_size_change_sample(self._sound, self.scale)
        except Exception:
            pass  # if you dont have numeric

    def _pre_physics(self) -> None:
        if self not in world.man_and_bots or self in world.clones:
            return

        for opponent in world.players:
            if opponent not in world.solids and opponent not in world.bots:
                continue
            if opponent is self or opponent.name == self.name:
                continue  # so bot cant pick up network image of self
            if opponent._flag._flag_taken:  # grab a flag
                continue
            if (
                distance(opponent._flag.pos, self.pos)
                < self.scale + opponent._flag.height() / 2
            ):
                self._flag_bag.append(opponent._flag)
                self._captured_list.append(opponent.name)

        if (
            distance(self.spawn_pos, self.pos) < self.scale + self._flag.height() / 2
            and self._flag.pos == self.spawn_pos
        ):  # bring it home
            self._captured = True
        if (
            distance(self.pos, self._flag.pos) < self.scale / 2
            and self._flag.pos != self.spawn_pos
            and not self._flag._flag_taken
        ):  # return your own flag
            self._returned = True

    def _should_collide(self) -> bool:
        return self is world.man or self in world.bots or self in world.clones

    def _post_grow(self, scale_difference: float) -> None:
        if self is world.man:  # opponents dont use this routine :(
            self._play_size_change_sound(scale_difference)
            if self._hit_sides.any_new_hit(self.last.hit_sides):
                hitwall.play(0)

    def _prepare_redraw_image(self) -> None:
        if self in world.man_and_bots and not self in world.clones:
            pygame.draw.circle(
                self.image,
                self._color,
                (int(self.orig_size.x / 2), int(self.orig_size.y / 2)),
                int(self.orig_size.x * 0.4 + 1),
                0,
            )  # could draw this circle onto a blank surface and then render that at subpixel places
