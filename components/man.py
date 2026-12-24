from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

import pygame
from pygame import Vector2

import config
import network
from display import display
from input_handler import input_state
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
    gotlife,
    hitwall,
    injure,
    jump,
)
from utils import distance, score_rank
from world import world

from .bullet import Bullet
from .physics_body import PhysicsBody
from .player import Player

if TYPE_CHECKING:
    from .flag import Flag


class Man(Player, PhysicsBody):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._flag_bag: list[Any] = []
        self._captured_list: list[str] = []
        self._captured = False
        self._returned = False
        self._state = 0
        self._jump_count = 0
        self._modified_scale = 0
        self.spawn_pos = Vector2(0, 0)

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
        if isinstance(self._projectile, PhysicsBody):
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
                self._vel_override.y = self._vel.y - 220 * (self.scale / 100)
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
        if isinstance(self._projectile, PhysicsBody):
            self._projectile._modified.update(1, 1)

        self._loadout.reset_projectiles()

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
                and [playertmp, self] not in world.list_of_deaths
            ):  # so no advantage to scaling; only add new deaths.
                world.list_of_deaths.append([playertmp, self])
        world.draw_list.remove(self.clone)
        world.draw_list.remove(self.clone.hook)
        input_state.focused = self

    def fire_weapon(self) -> None:
        self._loadout.fire(self)

    def stop_firing_weapon(self) -> None:
        self._loadout.stop_firing()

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
                BULLET: (
                    [
                        int(self._projectile.last.vel.x),
                        int(self._projectile.last.vel.y),
                    ]
                    if isinstance(self._projectile, PhysicsBody)
                    else [0, 0]
                ),
            },
            ANGLE: self._gun._angle,
            EXPLOSIVE: (
                self._projectile._explosive
                if isinstance(self._projectile, Bullet)
                else False
            ),
            CLONE_STATE: self.clone._state,
            GUN: self._scroll,
            FLAME: self._loadout.flame._on,
            LASER: self._loadout.laser0._on or self._loadout.laser0._firing_state,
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
            self._loadout.reset_projectiles()

            self.invalidate_render_cache()  # little hack to make colors update

            if on_reset_health is not None:
                on_reset_health()
            gotlife.play(distance(world.man.pos, self.pos))

    def take_damage(self, killer: Any) -> None:
        if not self.scale or self._last_health <= 0:
            return
        damage_multiplier = 0.1 if killer in world.bots else 1.0
        self._last_health = max(
            0.0,
            self._last_health - 0.2 * damage_multiplier * killer.scale / self.scale,
        )
        self.invalidate_render_cache()
        injure.play(0 if self is world.man else distance(world.man.pos, self.pos))
        if display.blurring and self is world.man:
            display.blur = display.BLUR_REQUESTED
        if self._last_health <= 0:
            if killer is not self:
                killer._score += 1
                scores = [p._score for p in world.man_and_bots]
                for p in world.man_and_bots:
                    p._position = score_rank(p._score, scores)
                    p.invalidate_render_cache()
            if self is world.man:
                display.blur = display.BLUR_OFF
            self._target_found = 0
            self.pos.update(self.spawn_pos)
            self._vel_override.update(0, 0)
            self._modified.update(1, 1)
            self._force.update(0, 0)
            self.hook.unlatch()
            self.scale = 30
            self._loadout.reset_projectiles()
            self._last_health = 1.0
            self.invalidate_render_cache()
            gotlife.play(distance(world.man.pos, self.pos))

    def heal(self) -> None:
        if self.scale:
            self._last_health = min(self._last_health + 0.2 / self.scale * 30, 1.0)
            self.invalidate_render_cache()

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

    def _apply_forces(self) -> None:
        if self is world.man or self is world.man.clone:
            self._force.y += 22 * self.scale / 100  # gravity

    def _play_size_change_sound(self, scale_difference: float) -> None:
        if self._modified_scale == 1 and scale_difference != 0:
            self._tone_player.play(
                800 * (config.DEFAULT_PLAYER_SCALE / self.scale) ** 0.5
            )
        else:
            self._tone_player.stop()

    def _pre_physics(self) -> None:
        if (
            self not in world.man_and_bots
            or self in world.clones
            or not network.is_server_connected()
        ):
            return

        for opponent in world.players:
            if opponent not in world.solids and opponent not in world.bots:
                continue
            if opponent is self or opponent.name == self.name:
                continue  # so bot cant pick up network image of self
            if opponent._flag._flag_taken or opponent._flag in self._flag_bag:  # grab a flag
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
        if self in world.man_and_bots and self not in world.clones:
            pygame.draw.circle(
                self.image,
                self._color,
                (int(self.orig_size.x / 2), int(self.orig_size.y / 2)),
                int(self.orig_size.x * 0.4 + 1),
                0,
            )  # could draw this circle onto a blank surface and then render that at subpixel places
