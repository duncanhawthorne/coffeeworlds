"""Autonomous bot controller inheriting from `Man`.

Navigation modes (selected via `config.USE_WAYPOINT_ROADMAP` and `config.BOT_USE_PHYSICS`):
1. **Physics Roadmap Mode** (default): Follows `world.roadmap` paths using the exact same
   physics primitives as a human player (`apply_horizontal_force`, `jump`, `start_scaling`,
   and grappling `hook`). Temporarily penalizes waypoints after repeated stuck events so
   replanning explores alternate routes.
2. **Flight Roadmap Mode** (`BOT_USE_PHYSICS = False`): Directly steers velocity along
   roadmap edges with local angular sliding around grazed corners.
3. **Legacy Wall-Follower** (`USE_WAYPOINT_ROADMAP = False`): Reactive CW/CCW wall-hugging
   with ghost-bot lookahead simulation (`_simulate_wall_route`) and grid loop detection.

Targeting & combat:
- Bots target non-bot players (and flags/hearts when applicable), ignoring other bots in
  `world.bots` so multiple bots do not chase or shoot each other.
- `_solve_ballistic_aim` solves parabolic bullet intercept trajectories and verifies arc
  clearance before firing.
"""

from __future__ import annotations

import math
from pygame import Vector2
from typing import Any

import config
import network
from runtime import runtime
from sound import pistolfire
from utils import distance, find_angle
from world import world
from .bot_wall_nav import LegacyWallFollowerMixin, NavStrategy
from .man import Man


class Bot(Man, LegacyWallFollowerMixin):
    STARTUP_DELAY = 10 / 60  # seconds (equivalent to 10 frames at 60 FPS)
    FIRE_COOLDOWN = 10 / 60  # seconds (equivalent to 10 frames at 60 FPS)
    MOVE_SPEED = 70.0
    AVOID_SPEED = 55.0 / 3
    MIN_BOT_SCALE = 15.0
    LOW_HEALTH_THRESHOLD = 0.5
    _SCAN_DIRECTIONS = 24
    _STUCK_CHECK_INTERVAL = 0.4
    _ROADMAP_REPLAN_INTERVAL = 0.75
    _ON_NETWORK_CHECK_INTERVAL = 0.2
    _STUCK_PENALTY_DURATION = 8.0
    _DIAG_INTERVAL = 0.5

    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._init_wall_follower()
        self._move_angle = 0.0

        self._stuck_timer = 0.0
        self._stuck_count = 0
        self._stuck_anchor = Vector2(0.0, 0.0)
        self._escape_timer = 0.0
        self._escape_angle = 0.0
        self._roadmap_path: list[Vector2] = []
        self._roadmap_replan_timer = self._ROADMAP_REPLAN_INTERVAL
        self._diag_timer = 0.0
        self._jump_cooldown = 0.0
        self._hook_timer = 0.0
        self._hook_cooldown = 0.0
        self._hook_aim_angle = 0.0
        self._physics_unstuck_timer = 0.0
        self._physics_unstuck_dir = 1
        self._off_network_timer = 0.0
        self._on_network_check_timer = self._ON_NETWORK_CHECK_INTERVAL
        self._is_on_network_cached = True
        self._penalized_waypoints: list[tuple[Vector2, float]] = []
        self._no_los_timer = 0.0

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
        if world.collision_map is not None and hasattr(world.collision_map, "array"):
            return world.collision_map.has_terrain_los(self.pos, target_pos, step=8.0)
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

    def _ray_free_distance(
        self, angle: float, max_dist: float, body_scale: float | None = None
    ) -> float:
        scale = self.scale if body_scale is None else body_scale
        aspect = self.orig_size.y / self.orig_size.x if self.orig_size.x > 0 else 1.0
        half_w = max(scale, scale * aspect) * 0.55
        step = max(8.0, scale * 0.35)
        if world.collision_map is not None and hasattr(world.collision_map, "array"):
            return world.collision_map.ray_free_distance(
                self.pos, angle, max_dist, half_w, step
            )
        steps = max(1, int(max_dist / step))
        dx = math.sin(angle)
        dy = math.cos(angle)
        px = dy * half_w
        py = -dx * half_w
        cleared = 0.0
        for i in range(steps + 1):
            d = min(max_dist, i * step)
            total = d + half_w
            cx = self.pos.x + dx * total
            cy = self.pos.y + dy * total
            if (
                world.solid_at(Vector2(cx, cy), ignore=self) is not None
                or world.solid_at(Vector2(cx + px, cy + py), ignore=self) is not None
                or world.solid_at(Vector2(cx - px, cy - py), ignore=self) is not None
            ):
                return cleared
            cleared = d
        return max_dist

    def _is_direction_clear(
        self, angle: float, dist: float, body_scale: float | None = None
    ) -> bool:
        return self._ray_free_distance(angle, dist, body_scale=body_scale) >= dist

    def _sense_wall_angle_at(
        self, pos: Vector2, scale: float, directions: int | None = None
    ) -> float | None:
        """Return the angle pointing toward the nearest surrounding wall at pos, or None."""
        feel_inner = scale * 0.55
        feel_outer = scale * 1.15
        wx = 0.0
        wy = 0.0
        hits = 0
        n_dirs = self._SCAN_DIRECTIONS if directions is None else directions
        step_angle = 2 * math.pi / n_dirs
        for s in range(n_dirs):
            ang = s * step_angle
            dx = math.sin(ang)
            dy = math.cos(ang)
            for r in (feel_inner, feel_outer):
                probe = Vector2(pos.x + dx * r, pos.y + dy * r)
                if world.solid_at(probe, ignore=self) is not None:
                    weight = 2.0 if r == feel_inner else 1.0
                    wx += dx * weight
                    wy += dy * weight
                    hits += 1
                    break
        if hits == 0 or (wx == 0.0 and wy == 0.0):
            return None
        return math.atan2(wx, wy) % (2 * math.pi)

    def _sense_wall_angle(self) -> float | None:
        return self._sense_wall_angle_at(self.pos, self.scale)

    def _best_escape_angle(self) -> float:
        step_angle = 2 * math.pi / self._SCAN_DIRECTIONS
        best_angle = self._move_angle + math.pi
        best_clearance = -1.0
        for s in range(self._SCAN_DIRECTIONS):
            angle = s * step_angle
            clearance = self._ray_free_distance(
                angle, self.scale * 4.0, body_scale=self.MIN_BOT_SCALE
            )
            if (
                abs((angle - self._move_angle + math.pi) % (2 * math.pi) - math.pi)
                < 0.6
            ):
                clearance *= 0.6
            if clearance > best_clearance:
                best_clearance = clearance
                best_angle = angle
        return best_angle

    def _update_target(self) -> None:
        """Select the bot's current objective (flag return, flag chase, low-health heart, or nearest non-bot player)."""
        online = network.is_server_connected()
        new_target: Any = None

        if online and len(self._flag_bag) != 0:
            new_target = self.spawn_pos
        elif (
            online
            and runtime.elapsed_time >= self.STARTUP_DELAY
            and self._flag.pos != self.spawn_pos
        ):
            new_target = self._flag._holder if self._flag._flag_taken else self._flag
        elif self._last_health < self.LOW_HEALTH_THRESHOLD:
            available_hearts = [h for h in world.hearts if h._full_state == 1]
            if available_hearts:
                new_target = min(
                    available_hearts, key=lambda h: distance(h.pos, self.pos)
                )

        if new_target is None:
            candidates: list[Any] = []
            for player in world.players:
                if player is self or player in world.bots:
                    continue
                candidates.append(player)
                if online and not player._flag._flag_taken:
                    candidates.append(player._flag)
            if candidates:
                new_target = min(
                    candidates, key=lambda item: distance(item.pos, self.pos)
                )

        if new_target is not None and new_target is not self._target:
            self._target = new_target
            self._target_found = 1
            self._nav_strategy = NavStrategy.DIRECT
            self._nav_budget = self._BASE_WALL_BUDGET
            self._nav_history.clear()

    def _update_scale(self, desired_angle: float, direct_clear: bool) -> None:
        """Dynamically shrink to squeeze through tight passages/corners, or grow in open rooms to climb higher."""
        self.clamp_min_scale()
        gap_lookahead = max(self.scale * 1.5, 40.0)
        can_squeeze_through = not direct_clear and self._is_direction_clear(
            desired_angle, gap_lookahead, body_scale=self.MIN_BOT_SCALE
        )
        wall_mode = self._nav_strategy in (NavStrategy.WALL_CW, NavStrategy.WALL_CCW)
        tight_passage = wall_mode and not self._is_direction_clear(
            self._move_angle, self.scale * 1.4
        )
        escaping = self._nav_strategy is NavStrategy.ESCAPE or self._escape_timer > 0
        target_scale = (
            config.DEFAULT_PLAYER_SCALE
            if config.BOT_USE_PHYSICS
            else config.DEFAULT_BOT_SCALE
        )
        # In physics mode, allow growing larger in open rooms when climbing high so jump & hook reach ceilings
        if (
            config.BOT_USE_PHYSICS
            and self._roadmap_path
            and (self._roadmap_path[0].y - self.pos.y) < -150.0
            and direct_clear
            and not self.last.hit_sides.any()
        ):
            target_scale = 90.0
        if self.scale > self.MIN_BOT_SCALE and (
            escaping
            or self.last.hit_sides.is_pinched()
            or (
                config.USE_WAYPOINT_ROADMAP
                and (self.last.hit_sides.any() or not direct_clear)
            )
            or can_squeeze_through
            or tight_passage
            or (config.BOT_USE_PHYSICS and self.scale > target_scale + 4.0)
        ):
            self.start_scaling(-5)
        elif (
            self.scale < target_scale
            and direct_clear
            and not self.last.hit_sides.any()
            and self._is_direction_clear(
                self._move_angle,
                self.scale * 1.5,
                body_scale=min(target_scale, self.scale * 1.3),
            )
        ):
            self.start_scaling(+5)
        else:
            self.stop_scaling()

    def _find_visible_enemy(self) -> Any | None:
        visible = [
            p
            for p in world.players
            if p is not self and p not in world.bots and self._has_line_of_sight(p.pos)
        ]
        if not visible:
            return None
        return min(visible, key=lambda p: distance(p.pos, self.pos))

    def _solve_ballistic_aim(self, enemy: Any) -> float | None:
        """Solve for gun angle to hit a moving/falling enemy with a parabolic bullet, verifying arc clearance."""
        if self.scale <= 0:
            return None
        v_b = config.PISTOL_SPEED * (self.scale / 100.0)
        if distance(self.pos, enemy.pos) > v_b * 22.0:
            return None
        g_b = (config.GRAVITY_SCALE * 2.0) * (self.scale / 100.0)
        g_e = (
            (config.GRAVITY_SCALE * 2.0) * (enemy.scale / 100.0)
            if not enemy.last.hit_sides.bottom
            else 0.0
        )

        # Find the earliest physics-time T (t * 12) where required launch speed <= v_b
        evx, evy = enemy.last.vel.x, enemy.last.vel.y
        bvx, bvy = self.last.vel.x, self.last.vel.y
        best_t: float | None = None
        best_theta: float | None = None

        t_prev = 0.25
        for step in range(1, 31):
            t_cur = 0.25 + step * 0.70  # up to ~21.25 physics units (~1.77s real time)
            ex = enemy.pos.x + evx * t_cur
            ey = enemy.pos.y + evy * t_cur + 0.5 * g_e * t_cur * t_cur
            req_vx = (ex - self.pos.x) / t_cur - bvx
            req_vy = (ey - self.pos.y - 0.5 * g_b * t_cur * t_cur) / t_cur - bvy
            if math.hypot(req_vx, req_vy) <= v_b:
                # Refine exact intercept time T via 6-step binary search on [t_prev, t_cur]
                lo, hi = t_prev, t_cur
                for _ in range(6):
                    mid = (lo + hi) * 0.5
                    mex = enemy.pos.x + evx * mid
                    mey = enemy.pos.y + evy * mid + 0.5 * g_e * mid * mid
                    mvx = (mex - self.pos.x) / mid - bvx
                    mvy = (mey - self.pos.y - 0.5 * g_b * mid * mid) / mid - bvy
                    if math.hypot(mvx, mvy) <= v_b:
                        hi = mid
                    else:
                        lo = mid
                best_t = hi
                fex = enemy.pos.x + evx * best_t
                fey = enemy.pos.y + evy * best_t + 0.5 * g_e * best_t * best_t
                fvx = (fex - self.pos.x) / best_t - bvx
                fvy = (fey - self.pos.y - 0.5 * g_b * best_t * best_t) / best_t - bvy
                best_theta = math.atan2(-fvx, -fvy) % (2 * math.pi)
                break
            t_prev = t_cur

        if best_t is None or best_theta is None:
            return None

        # Verify the actual parabolic bullet arc is clear of walls up to the predicted hit point
        lvx = -v_b * math.sin(best_theta) + bvx
        lvy = -v_b * math.cos(best_theta) + bvy
        samples = max(4, int(best_t * 3))
        for i in range(1, samples):
            tau = best_t * (i / samples)
            px = self.pos.x + lvx * tau
            py = self.pos.y + lvy * tau + 0.5 * g_b * tau * tau
            hit = world.solid_at(Vector2(px, py), ignore=self)
            if hit is not None and hit is not enemy:
                return None

        return best_theta

    def _try_fire(self, dt: float) -> None:
        """Attempt to fire a parabolic shot at the nearest non-bot enemy with a clear ballistic arc."""
        if config.DEBUG_DRAW_ROADMAP:
            return
        self._fire_timer += dt
        if self._fire_timer < self.FIRE_COOLDOWN or not self._projectile._has_hit:
            return
        candidates = sorted(
            (p for p in world.players if p is not self and p not in world.bots),
            key=lambda p: distance(p.pos, self.pos),
        )
        for enemy in candidates:
            aim_angle = self._solve_ballistic_aim(enemy)
            if aim_angle is not None:
                self._gun._angle = aim_angle
                self._fire_timer = 0.0
                self.fire_bullet(
                    config.PISTOL_SPEED, False, pistolfire, distance(self.pos, world.man.pos)
                )
                return

    def update(self, dt: float) -> None:
        if self.name == "clone" and self._state == 0:
            return
        if self in world.bots:
            self._preupdate(dt)
        super().update(dt)

    def _resolve_roadmap_target(self, goal_pos: Vector2, dt: float) -> Vector2:
        """Maintain and advance the bot's roadmap path, throttling off-network checks and replanning when needed."""
        if not config.USE_WAYPOINT_ROADMAP or world.roadmap is None:
            return goal_pos

        if distance(self.pos, goal_pos) <= 180.0 and self._has_line_of_sight(goal_pos):
            self._roadmap_path.clear()
            self._roadmap_replan_timer = self._ROADMAP_REPLAN_INTERVAL
            return goal_pos

        self._on_network_check_timer += dt
        if self._on_network_check_timer >= self._ON_NETWORK_CHECK_INTERVAL:
            self._on_network_check_timer = 0.0
            self._is_on_network_cached = world.roadmap.is_on_network(self.pos)

        if self._is_on_network_cached:
            self._off_network_timer = 0.0
        else:
            self._off_network_timer += dt

        if self._roadmap_path and not self._has_line_of_sight(self._roadmap_path[0]):
            self._no_los_timer += dt
        else:
            self._no_los_timer = 0.0

        self._roadmap_replan_timer += dt
        need_replan = (
            not self._roadmap_path
            or self._off_network_timer >= 2.0
            or self._no_los_timer >= 0.4
            or (
                self._roadmap_replan_timer >= self._ROADMAP_REPLAN_INTERVAL
                and distance(goal_pos, self._roadmap_path[-1]) > 220.0
            )
        )
        if need_replan:
            now = runtime.elapsed_time
            self._penalized_waypoints = [
                (pt, exp) for pt, exp in self._penalized_waypoints if exp > now
            ]
            pen_pts = [pt for pt, _ in self._penalized_waypoints] or None
            self._roadmap_path = world.roadmap.find_path(
                self.pos, goal_pos, penalized_points=pen_pts
            )
            self._roadmap_replan_timer = 0.0
            self._off_network_timer = 0.0
            self._no_los_timer = 0.0

        # Tight reach radius in flight mode; slightly wider in physics mode so floor-level waypoints pop cleanly
        reach_radius = (
            max(self.scale * 0.85, 22.0)
            if config.BOT_USE_PHYSICS
            else max(self.scale * 0.5, 16.0)
        )
        while (
            self._roadmap_path
            and distance(self.pos, self._roadmap_path[0]) <= reach_radius
        ):
            self._roadmap_path.pop(0)

        # In physics mode, advance past wp0 if we already have clear LOS to wp1 and have progressed past wp0
        if config.BOT_USE_PHYSICS:
            normal_pass_radius = max(self.scale * 2.5, 90.0)
            while len(self._roadmap_path) >= 2:
                wp0 = self._roadmap_path[0]
                wp1 = self._roadmap_path[1]
                if not self._has_line_of_sight(wp1):
                    break
                closer_to_next = distance(self.pos, wp1) < distance(wp0, wp1)
                passed_normal = (
                    (self.pos - wp0).dot(wp1 - wp0) > 0.0
                    and distance(self.pos, wp0) <= normal_pass_radius
                )
                if closer_to_next or passed_normal:
                    self._roadmap_path.pop(0)
                else:
                    break

        return self._roadmap_path[0] if self._roadmap_path else goal_pos

    def _find_local_slide_angle(self, desired_angle: float) -> float:
        """Pick the closest clear direction to desired_angle to slide past a grazed corner."""
        probe_dist = max(self.scale * 1.1, 24.0)
        step_angle = 2 * math.pi / self._SCAN_DIRECTIONS
        for s in range(1, self._SCAN_DIRECTIONS // 2 + 1):
            for sign in (1, -1):
                cand = (desired_angle + sign * s * step_angle) % (2 * math.pi)
                if self._is_direction_clear(cand, probe_dist):
                    return cand
        return self._best_escape_angle()

    def _update_roadmap_movement(self, steer_pos: Vector2, dt: float) -> None:
        """Stick tightly to the roadmap edges: shrink for narrow passages, slide/unwedge if snagged."""
        dist = distance(self.pos, steer_pos)
        desired_angle = find_angle(self.pos, steer_pos)
        lookahead = min(dist, max(self.scale * 1.1, 30.0))
        direct_clear = self._is_direction_clear(desired_angle, lookahead)
        fits_shrunk = direct_clear or self._is_direction_clear(
            desired_angle, lookahead, body_scale=self.MIN_BOT_SCALE
        )

        if self._escape_timer > 0:
            self._escape_timer = max(0.0, self._escape_timer - dt)
            self._move_angle = self._escape_angle
            speed = self.AVOID_SPEED
        elif self._target in world.players and not self._roadmap_path:
            shell_dist = (
                max(self.scale, self.height())
                + max(self._target.scale, self._target.height())
            ) * 0.5
            min_dist = shell_dist + 60.0
            stop_dist = shell_dist + 140.0
            if dist < min_dist:
                away_angle = (desired_angle + math.pi) % (2 * math.pi)
                self._move_angle = (
                    away_angle
                    if self._is_direction_clear(away_angle, self.scale)
                    else self._find_local_slide_angle(away_angle)
                )
                speed = self.AVOID_SPEED
            elif dist < stop_dist:
                self._move_angle = desired_angle
                speed = 0.0
            else:
                self._move_angle = (
                    desired_angle
                    if direct_clear or (fits_shrunk and not self.last.hit_sides.any())
                    else self._find_local_slide_angle(desired_angle)
                )
                speed = self.MOVE_SPEED
        else:
            self._move_angle = (
                desired_angle
                if direct_clear or (fits_shrunk and not self.last.hit_sides.any())
                else self._find_local_slide_angle(desired_angle)
            )
            speed = self.MOVE_SPEED if dist > 20 else self.MOVE_SPEED * dist / 20.0

        self._vel_override.update(
            speed * math.sin(self._move_angle),
            speed * math.cos(self._move_angle),
        )
        self._modified.update(1, 1)
        self._update_scale(desired_angle, direct_clear)

        if speed > 0 and self._escape_timer <= 0:
            self._stuck_timer += dt
            if self._stuck_timer >= 0.25:
                if distance(self.pos, self._stuck_anchor) < max(self.scale * 0.15, 4.0):
                    self._stuck_count += 1
                    wall_ang = self._sense_wall_angle()
                    if wall_ang is not None:
                        self._escape_angle = (wall_ang + math.pi) % (2 * math.pi)
                    else:
                        self._escape_angle = self._best_escape_angle()
                    self._escape_timer = 0.35
                    if self._stuck_count >= 2:
                        if self._roadmap_path:
                            self._penalized_waypoints.append(
                                (
                                    self._roadmap_path[0].copy(),
                                    runtime.elapsed_time + self._STUCK_PENALTY_DURATION,
                                )
                            )
                        self._roadmap_path.clear()
                        self._stuck_count = 0
                else:
                    self._stuck_count = 0
                self._stuck_anchor.update(self.pos)
                self._stuck_timer = 0.0
        elif speed == 0:
            self._stuck_timer = 0.0
            self._stuck_count = 0
            self._stuck_anchor.update(self.pos)

    def _find_hook_angle(self, steer_pos: Vector2) -> float | None:
        """Raycast upward/toward steer_pos and pick the solid anchor that best pulls toward steer_pos."""
        steps = int(70 * self.scale / 32)
        if steps <= 0:
            return None
        use_fast = world.collision_map is not None and hasattr(
            world.collision_map, "array"
        )
        if not use_fast:
            from .beam import Beam
        aim_target = Vector2(steer_pos.x, min(steer_pos.y, self.pos.y) - 80.0)
        base_angle = find_angle(self.pos, aim_target)
        min_hit_dist_sq = (self.scale * 1.2) ** 2
        best: tuple[float, float] | None = None
        for offset in (0.0, 0.25, -0.25, 0.5, -0.5, 0.8, -0.8, 1.1, -1.1):
            cand = (base_angle + offset) % (2 * math.pi)
            if math.cos(cand) > 0.25:
                continue
            if use_fast:
                assert world.collision_map is not None
                hit_pt = world.collision_map.raycast_terrain(self.pos, cand, steps)
            else:
                hit, hit_pt, _, _ = Beam.raycast(self.pos, cand, steps, ignore=self)
                if hit is None:
                    hit_pt = None
            if hit_pt is not None and self.pos.distance_squared_to(hit_pt) > min_hit_dist_sq:
                # Prefer anchors closer to steer_pos and higher above the bot
                score = distance(hit_pt, steer_pos) + (hit_pt.y - self.pos.y) * 0.5
                if best is None or score < best[0]:
                    best = (score, cand)
        return best[1] if best is not None else None

    def _update_physics_roadmap_movement(self, steer_pos: Vector2, dt: float) -> None:
        """Follow the roadmap using real gravity, horizontal running, jumping, and the grappling hook."""
        self._jump_cooldown = max(0.0, self._jump_cooldown - dt)
        self._hook_cooldown = max(0.0, self._hook_cooldown - dt)

        dist = distance(self.pos, steer_pos)
        dx = steer_pos.x - self.pos.x
        dy = steer_pos.y - self.pos.y
        desired_angle = find_angle(self.pos, steer_pos)
        lookahead = min(dist, max(self.scale * 1.1, 30.0))
        direct_clear = self._is_direction_clear(desired_angle, lookahead)

        # 1. Horizontal running (respecting shell-to-shell standoff near player target)
        move_dir = 0
        if self._physics_unstuck_timer > 0.0:
            self._physics_unstuck_timer = max(0.0, self._physics_unstuck_timer - dt)
            move_dir = self._physics_unstuck_dir
        elif self._target in world.players and not self._roadmap_path:
            shell_dist = (
                max(self.scale, self.height())
                + max(self._target.scale, self._target.height())
            ) * 0.5
            min_dist = shell_dist + 60.0
            stop_dist = shell_dist + 140.0
            if dist < min_dist:
                move_dir = -1 if dx >= 0 else 1
            elif dist >= stop_dist:
                move_dir = 1 if dx > 8.0 else (-1 if dx < -8.0 else 0)
        else:
            if dx > 3.0:
                move_dir = 1
            elif dx < -3.0:
                move_dir = -1

        if move_dir != 0:
            self.apply_horizontal_force(move_dir)

        # 2. Jumping (climb ledges or hop up toward higher waypoints)
        blocked_horiz = (move_dir > 0 and self.last.hit_sides.right) or (
            move_dir < 0 and self.last.hit_sides.left
        )
        want_jump = (
            (dy < -14.0 and (self.last.hit_sides.bottom or self._vel.y > 20.0))
            or (blocked_horiz and dy <= 20.0 and self.last.hit_sides.bottom)
        )
        if want_jump and self._jump_count < 2 and self._jump_cooldown <= 0.0:
            self.jump()
            self._jump_cooldown = 0.28

        # 3. Grappling hook (climb high waypoints, vertical shafts, or catch falls)
        if self.hook is not None:
            if self.hook._pressing_button3:
                self._hook_timer += dt
                self.hook.update_input(aim_angle=self._hook_aim_angle)
                anchor_dist = distance(self.pos, self._cross.pos)
                swung_past_anchor = (
                    self._hook_timer > 0.35
                    and (steer_pos.x - self._cross.pos.x)
                    * (self.pos.x - self._cross.pos.x)
                    > 0.0
                    and abs(self.pos.x - self._cross.pos.x) > self.scale
                )
                should_release = (
                    not self.hook._is_hooked
                    or (self.pos.y <= steer_pos.y + 15.0 and self._vel.y <= 40.0)
                    or anchor_dist < self.scale * 1.15
                    or swung_past_anchor
                    or (self.last.hit_sides.top and self._hook_timer > 0.2)
                    or self._hook_timer > 1.5
                )
                if should_release:
                    self.hook.detach()
                    self._hook_timer = 0.0
                    self._hook_cooldown = 0.25
            elif self._physics_unstuck_timer <= 0.0:
                need_hook = (
                    dy < -75.0
                    or (dy < -20.0 and self._jump_count >= 2)
                    or (self._vel.y > 140.0 and dy < 40.0)
                )
                if need_hook and self._hook_cooldown <= 0.0:
                    hook_angle = self._find_hook_angle(steer_pos)
                    if hook_angle is not None:
                        self._hook_aim_angle = hook_angle
                        self._hook_timer = 0.0
                        self.hook.start_firing()
                        self.hook.update_input(aim_angle=hook_angle)
                    else:
                        self._hook_cooldown = 0.15

        self._update_scale(desired_angle, direct_clear)

        # 4. Corner un-wedge recovery: if physically stuck, detach hook, step back, and hop clear
        trying_to_move = move_dir != 0 or abs(dy) > 20.0
        if trying_to_move and self._physics_unstuck_timer <= 0.0:
            self._stuck_timer += dt
            if self._stuck_timer >= 0.45:
                if distance(self.pos, self._stuck_anchor) < max(self.scale * 0.25, 8.0):
                    self._stuck_count += 1
                    if self.hook is not None and self.hook._pressing_button3:
                        self.hook.detach()
                        self._hook_timer = 0.0
                        self._hook_cooldown = 0.35
                    if self.last.hit_sides.right:
                        self._physics_unstuck_dir = -1
                    elif self.last.hit_sides.left:
                        self._physics_unstuck_dir = 1
                    else:
                        self._physics_unstuck_dir = -move_dir if move_dir != 0 else 1
                    self._physics_unstuck_timer = 0.35
                    if self._jump_count < 2:
                        self.jump()
                        self._jump_cooldown = 0.28
                    if self._stuck_count >= 2:
                        if self._roadmap_path:
                            self._penalized_waypoints.append(
                                (
                                    self._roadmap_path[0].copy(),
                                    runtime.elapsed_time + self._STUCK_PENALTY_DURATION,
                                )
                            )
                        self._roadmap_path.clear()
                        self._stuck_count = 0
                else:
                    self._stuck_count = 0
                self._stuck_anchor.update(self.pos)
                self._stuck_timer = 0.0
        elif not trying_to_move:
            self._stuck_timer = 0.0
            self._stuck_count = 0
            self._stuck_anchor.update(self.pos)

        self._diag_timer += dt
        if config.DEBUG_PRINT_NAV and self._diag_timer >= self._DIAG_INTERVAL:
            self._diag_timer = 0.0
            hits = (
                ("L" if self.last.hit_sides.left else "")
                + ("R" if self.last.hit_sides.right else "")
                + ("T" if self.last.hit_sides.top else "")
                + ("B" if self.last.hit_sides.bottom else "")
            ) or "-"
            if self.hook is not None and self.hook._pressing_button3:
                hk = (
                    f"1({int(self._cross.pos.x)},{int(self._cross.pos.y)})"
                    if self.hook._is_hooked
                    else "M"
                )
            else:
                hk = "0"
            pts = ",".join(f"({int(p.x)},{int(p.y)})" for p in self._roadmap_path[:2])
            extra = f"+{len(self._roadmap_path) - 2}" if len(self._roadmap_path) > 2 else ""
            print(
                f"P {runtime.elapsed_time:.1f} p({int(self.pos.x)},{int(self.pos.y)}) "
                f"v({int(self._vel.x)},{int(self._vel.y)}) s{int(self.scale)} h{hits} "
                f"j{self._jump_count} k{hk} u{self._physics_unstuck_timer:.1f} "
                f"o{self._off_network_timer:.1f} n{self._no_los_timer:.1f} "
                f"c{self._stuck_count} [{pts}{extra}]"
            )

    def _preupdate(self, dt: float) -> None:
        self._print_collision_map()
        self._update_target()
        goal_pos = self._target_pos()
        if config.USE_WAYPOINT_ROADMAP and world.roadmap is not None:
            steer_pos = self._resolve_roadmap_target(goal_pos, dt)
            if config.BOT_USE_PHYSICS:
                self._update_physics_roadmap_movement(steer_pos, dt)
            else:
                self._update_roadmap_movement(steer_pos, dt)
        elif config.USE_LEGACY_WALL_FOLLOWER:
            self._update_movement(goal_pos, dt)
        self._gun._angle = math.pi + find_angle(self.pos, goal_pos)
        self._projectile._force.y += config.GRAVITY_SCALE * self.scale / 100
        self._try_fire(dt)
