import contextlib
from collections.abc import Callable
from typing import Any

import pygame
from pygame import Vector2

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
    POSITION,
    SCALE,
    SCORE,
    VELOCITY,
)
from runtime import runtime
from sound import fire, gotlife, injure, play_size_change_sample
from utils import distance, score_rank
from world import world

from .bullet import Bullet
from .physics_body import PhysicsBody
from .player import Player
from .previous_state import PreviousState


class OtherPlayer(Player):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._vel = Vector2(0.0, 0.0)
        self.last = PreviousState()
        self._time_since_update = 0.0
        self._last_scroll = 0
        self._last_scale_sound_time = 0.0

    def reset_update_timer(self) -> None:
        self._time_since_update = 0.0

    def update(self, dt: float) -> None:
        """Skips local physics/collision and extrapolates from network velocity."""
        self._update_color()

        if self._time_since_update > 0.0:  # in case the server is slow
            self.pos += self._vel * (dt * PhysicsBody.PHYSICS_RATE)
        self._time_since_update += dt

    def apply_server_state(
        self,
        player_data: dict[str, Any],
        scores: list[Any],
        on_flag_drop: Callable[[str | int], None] | None = None,
        on_reset_health: Callable[[str | int], None] | None = None,
    ) -> None:
        new_scroll = player_data[GUN]
        if new_scroll != self._last_scroll:
            self._scroll = self._last_scroll
            self.select_weapon(new_scroll)
        self._last_scroll = self._scroll

        self._flag.sync_from_server(
            player_data[FLAG],
            world.potential_opponents + [world.man],
        )

        self._score = player_data[SCORE]
        self._position = score_rank(self._score, scores)
        if player_data[HEALTH] < self._last_health:
            injure.play(distance(world.man.pos, self.pos))

        if player_data[HEALTH] > self._last_health:
            gotlife.play(distance(world.man.pos, self.pos))

        self._last_health = player_data[HEALTH]

        self.scale = player_data[SCALE]
        with contextlib.suppress(
            TypeError, ValueError, ZeroDivisionError, ImportError, NotImplementedError
        ):
            if (
                self.scale != self.last.scale
                and runtime.elapsed_time - self._last_scale_sound_time >= 2 / 60
            ):
                self._last_scale_sound_time = runtime.elapsed_time
                # probably should have the sound belonging to the opponent
                play_size_change_sample(
                    self._sound,
                    self.scale,
                    distance(self.pos, world.man.pos),
                )
        self.last.scale = self.scale

        self._vel.update(
            player_data[VELOCITY][MAN][0],
            player_data[VELOCITY][MAN][1],
        )
        self.pos.update(
            player_data[POSITION][MAN][0],
            player_data[POSITION][MAN][1],
        )
        self._time_since_update = 0.0

        bullet_vel = player_data[VELOCITY][BULLET]
        if (
            player_data[CLONE_STATE] == 0
            and (bullet_vel[0] != 0 or bullet_vel[1] != 0)
            and isinstance(self._projectile, Bullet)
            and self._projectile._has_hit
        ):  # send out bullet
            fire.play(distance(world.man.pos, self.pos))
            self._projectile._has_hit = False
            self._projectile.pos.update(
                player_data[POSITION][BULLET][0],
                player_data[POSITION][BULLET][1],
            )
            self._projectile._vel_override.update(bullet_vel[0], bullet_vel[1])
            self._projectile._modified.update(1, 1)
            self._projectile._explosive = player_data[EXPLOSIVE]

        if (
            isinstance(self._projectile, Bullet)
            and bullet_vel[0] == 0
            and bullet_vel[1] == 0
        ):  # it must be back
            self._projectile._has_hit = True  # should cause a place reset

        self._gun._angle = player_data[ANGLE]
        self.hook.sync_from_server(
            player_data[HOOK],
            distance(world.man.pos, self.pos),
        )

        self._cross.pos.update(
            player_data[POSITION][HOOK][0],
            player_data[POSITION][HOOK][1],
        )

        if player_data[CLONE_STATE] == 1:
            if self.clone not in world.draw_list:
                world.draw_list.append(self.clone)
                world.draw_list.append(self.clone.hook)
            self.clone.pos.update(
                player_data[POSITION][CLONE][0],
                player_data[POSITION][CLONE][1],
            )
            self.clone.scale = player_data[CLONE_SCALE]

            self.clone.hook.sync_from_server(
                player_data[CLONE_HOOK],
                distance(input_state.focused.pos, self.clone.pos),
            )
            self.hook.unlatch()
        else:
            if self.clone in world.draw_list:
                world.draw_list.remove(self.clone)
                world.draw_list.remove(self.clone.hook)

        self.clone._cross.pos.update(
            player_data[POSITION][CLONE_HOOK][0],
            player_data[POSITION][CLONE_HOOK][1],
        )
        self._loadout.flame._on = player_data[FLAME]
        self._loadout.laser0._on = player_data[LASER]

    def _prepare_redraw_image(self) -> None:
        with contextlib.suppress(AttributeError, TypeError):
            pygame.draw.circle(
                self.image,
                self._color,
                (int(self.orig_size.x / 2), int(self.orig_size.y / 2)),
                int(self.orig_size.x * 0.4 + 1),
                0,
            )
