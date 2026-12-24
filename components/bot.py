import math
from typing import Any

from pygame import Vector2

import config
import network
from runtime import runtime
from sound import pistolfire
from utils import distance, find_angle
from world import world

from .man import Man


class Bot(Man):
    STARTUP_DELAY = 10 / 60  # seconds (equivalent to 10 frames at 60 FPS)
    FIRE_COOLDOWN = 10 / 60  # seconds (equivalent to 10 frames at 60 FPS)
    MOVE_SPEED = 70.0 / 3
    AVOID_SPEED = 55.0 / 3
    MIN_BOT_SCALE = 15.0
    _SCAN_DIRECTIONS = 24
    _STUCK_CHECK_INTERVAL = 0.4

    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._anticlockwise = 1
        self._best_dist = float("inf")
        self._wall_following = False
        self._move_angle = 0.0
        self._stuck_timer = 0.0
        self._stuck_anchor = Vector2(0.0, 0.0)
        self._fire_timer = self.FIRE_COOLDOWN
        self._target_found = 0
        self._target: Any
        try:
            self._target = world.man
        except AttributeError:
            self._target = Vector2()

    def _target_pos(self) -> Vector2:
        return self._target.pos if hasattr(self._target, "pos") else self._target

    def _has_line_of_sight(self, target_pos: Vector2) -> bool:
        dist = distance(self.pos, target_pos)
        if dist <= 1.0:
            return True
        angle = find_angle(self.pos, target_pos)
        dx = math.sin(angle)
        dy = math.cos(angle)
        step = 8.0
        steps = max(1, int(dist / step))
        for i in range(1, steps + 1):
            d = min(dist, i * step)
            probe = Vector2(self.pos.x + dx * d, self.pos.y + dy * d)
            if world.solid_at(probe, ignore=self) is not None:
                return False
        return True

    def _is_direction_clear(
        self, angle: float, dist: float, body_scale: float | None = None
    ) -> bool:
        scale = self.scale if body_scale is None else body_scale
        step = max(8.0, scale * 0.35)
        steps = max(1, int(dist / step))
        dx = math.sin(angle)
        dy = math.cos(angle)
        # Perpendicular vector wider than the bot's 0.5*scale hitbox to clear corners
        px = dy * (scale * 0.55)
        py = -dx * (scale * 0.55)
        half_w = scale * 0.55
        for i in range(steps + 1):
            d = min(dist, i * step) + half_w
            cx = self.pos.x + dx * d
            cy = self.pos.y + dy * d
            if (
                world.solid_at(Vector2(cx, cy), ignore=self) is not None
                or world.solid_at(Vector2(cx + px, cy + py), ignore=self) is not None
                or world.solid_at(Vector2(cx - px, cy - py), ignore=self) is not None
            ):
                return False
        return True

    def _update_scale(self, desired_angle: float, direct_clear: bool) -> None:
        self.clamp_min_scale()
        gap_lookahead = max(self.scale * 1.5, 40.0)
        can_squeeze_through = not direct_clear and self._is_direction_clear(
            desired_angle, gap_lookahead, body_scale=self.MIN_BOT_SCALE
        )
        tight_passage = self._wall_following and not self._is_direction_clear(
            self._move_angle, self.scale * 1.4
        )
        if self.scale > self.MIN_BOT_SCALE and (
            self.last.hit_sides.is_pinched() or can_squeeze_through or tight_passage
        ):
            self.start_scaling(-5)
        elif (
            self.scale < config.DEFAULT_BOT_SCALE
            and direct_clear
            and not self.last.hit_sides.any()
            and self._is_direction_clear(
                self._move_angle,
                self.scale * 1.5,
                body_scale=min(config.DEFAULT_BOT_SCALE, self.scale * 1.3),
            )
        ):
            self.start_scaling(+5)
        else:
            self.stop_scaling()

    def _update_target(self) -> None:
        online = network.is_server_connected()

        if online and len(self._flag_bag) != 0:
            if self._target is not self.spawn_pos:
                self._target = self.spawn_pos
                self._target_found = 1
                self._wall_following = False
            return

        if (
            online
            and runtime.elapsed_time >= self.STARTUP_DELAY
            and self._flag.pos != self.spawn_pos
        ):
            rescue_target = (
                self._flag._holder if self._flag._flag_taken else self._flag
            )
            if self._target is not rescue_target:
                self._target = rescue_target
                self._target_found = 1
                self._wall_following = False
            return

        candidates: list[Any] = []
        for player in world.players:
            if player is self:
                continue
            candidates.append(player)
            if online:
                candidates.append(player._flag)

        if candidates:
            closest = min(candidates, key=lambda item: distance(item.pos, self.pos))
            if closest is not self._target:
                self._target = closest
                self._wall_following = False
            self._target_found = 1

    def _choose_wall_direction(self, desired_angle: float) -> None:
        probe_dist = self.scale * 1.5
        step_angle = 2 * math.pi / self._SCAN_DIRECTIONS

        ccw_steps = self._SCAN_DIRECTIONS
        cw_steps = self._SCAN_DIRECTIONS
        for s in range(1, self._SCAN_DIRECTIONS // 2 + 1):
            if ccw_steps == self._SCAN_DIRECTIONS and self._is_direction_clear(
                desired_angle + s * step_angle, probe_dist
            ):
                ccw_steps = s
            if cw_steps == self._SCAN_DIRECTIONS and self._is_direction_clear(
                desired_angle - s * step_angle, probe_dist
            ):
                cw_steps = s
            if ccw_steps != self._SCAN_DIRECTIONS and cw_steps != self._SCAN_DIRECTIONS:
                break

        self._anticlockwise = 1 if ccw_steps <= cw_steps else -1

    def _find_clear_angle(self, desired_angle: float) -> float:
        step_angle = 2 * math.pi / self._SCAN_DIRECTIONS
        probe_dist = self.scale * 1.4

        for s in range(1, self._SCAN_DIRECTIONS):
            candidate = desired_angle + self._anticlockwise * s * step_angle
            if self._is_direction_clear(candidate, probe_dist):
                return candidate
        return desired_angle + math.pi

    def _update_movement(self, target_pos: Vector2, dt: float) -> None:
        dist = distance(self.pos, target_pos)
        desired_angle = find_angle(self.pos, target_pos)
        lookahead = min(dist, self.scale * 2.0)
        direct_clear = self._is_direction_clear(desired_angle, lookahead)

        if self._wall_following:
            if direct_clear and (
                dist < self._best_dist - self.scale * 0.5
                or self._is_direction_clear(desired_angle, dist)
            ):
                self._wall_following = False
        elif not direct_clear:
            self._choose_wall_direction(desired_angle)
            self._best_dist = dist
            self._wall_following = True

        if self._wall_following:
            self._move_angle = self._find_clear_angle(desired_angle)
            speed = self.AVOID_SPEED
        elif self._target in world.players:
            min_dist = (self.scale + self._target.scale) * 1.2
            stop_dist = (self.scale + self._target.scale) * 2.0
            if dist < min_dist:
                # Back off so the bot doesn't sit on top of the player and trap them
                away_angle = desired_angle + math.pi
                self._move_angle = (
                    away_angle
                    if self._is_direction_clear(away_angle, self.scale)
                    else self._find_clear_angle(away_angle)
                )
                speed = self.AVOID_SPEED
            elif dist < stop_dist:
                self._move_angle = desired_angle
                speed = 0.0
            else:
                self._move_angle = desired_angle
                speed = self.MOVE_SPEED
        else:
            self._move_angle = desired_angle
            speed = self.MOVE_SPEED if dist > 40 else self.MOVE_SPEED * dist / 40.0

        self._vel_override.update(
            speed * math.sin(self._move_angle),
            speed * math.cos(self._move_angle),
        )
        self._modified.update(1, 1)
        self._update_scale(desired_angle, direct_clear)

        if speed > 0:
            self._stuck_timer += dt
            if self._stuck_timer >= self._STUCK_CHECK_INTERVAL:
                if distance(self.pos, self._stuck_anchor) < self.scale * 0.2:
                    self._anticlockwise *= -1
                    self._best_dist = dist
                    self._wall_following = True
                self._stuck_anchor.update(self.pos)
                self._stuck_timer = 0.0
        else:
            self._stuck_timer = 0.0
            self._stuck_anchor.update(self.pos)

    def _try_fire(self, target_pos: Vector2, dt: float) -> None:
        self._fire_timer += dt
        if (
            self._target in world.players
            and self._fire_timer >= self.FIRE_COOLDOWN  # not such rapid firing
            and self._projectile._has_hit  # make sure in sync
            and self._has_line_of_sight(target_pos)
        ):
            self._fire_timer = 0.0
            self.fire_bullet(
                500, False, pistolfire, distance(self.pos, world.man.pos)
            )  # possible fix me, changed from self.projectile.scale

    def update(self, dt: float) -> None:
        if self.name == "clone" and self._state == 0:
            return
        if self in world.bots:
            self._preupdate(dt)
        super().update(dt)

    def _preupdate(self, dt: float) -> None:
        self._update_target()
        target_pos = self._target_pos()
        self._update_movement(target_pos, dt)
        self._gun._angle = math.pi + find_angle(self.pos, target_pos)
        self._projectile._force.y += 22 * self.scale / 100
        self._try_fire(target_pos, dt)
