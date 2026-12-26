"""Legacy reactive CW/CCW wall-following navigation mixin for `Bot`.

Kept behind `config.USE_LEGACY_WALL_FOLLOWER` (disabled by default) as a fallback
when `config.USE_WAYPOINT_ROADMAP` is disabled.
"""

from __future__ import annotations

import math
from enum import Enum, auto
from typing import Any

from pygame import Vector2

import config
from runtime import runtime
from utils import collision_pixel_is_solid, distance, find_angle
from world import world


class NavStrategy(Enum):
    DIRECT = auto()
    WALL_CW = auto()
    WALL_CCW = auto()
    ESCAPE = auto()


class LegacyWallFollowerMixin:
    """Mixin providing reactive CW/CCW wall-hugging, ghost-bot lookahead, and grid loop detection."""

    _BASE_WALL_BUDGET = 18.0
    _MAX_WALL_BUDGET = 45.0
    _ESCAPE_DURATION = 0.7
    _HISTORY_LIMIT = 6
    _GRID_DIVISIONS = 100
    _MAP_PRINT_DIVISIONS = 200
    _LOOP_REVISIT_MIN_AGE = 1.5
    DEBUG_LOG = False
    DEBUG_PRINT_MAP = False
    _map_printed = False

    def _init_wall_follower(self) -> None:
        self._nav_strategy = NavStrategy.DIRECT
        self._nav_history: list[NavStrategy] = []
        self._nav_timer = 0.0
        self._nav_budget = self._BASE_WALL_BUDGET
        self._dir_timer = 0.0
        self._wall_start_dist = float("inf")
        self._wall_start_pos = Vector2(0.0, 0.0)
        self._wall_contacted = False
        self._last_wall_angle = 0.0

        self._current_cell: tuple[int, int] | None = None
        self._visited_cells: dict[tuple[int, int], float] = {}
        self._visited_order: list[tuple[int, int]] = []
        self._loop_count = 0

    def _record_nav_strategy(self, strategy: NavStrategy) -> None:
        self._nav_history.append(strategy)
        if len(self._nav_history) > self._HISTORY_LIMIT:
            self._nav_history.pop(0)

    def _is_oscillating(self) -> bool:
        wall_entries = [
            s
            for s in self._nav_history[-4:]
            if s in (NavStrategy.WALL_CW, NavStrategy.WALL_CCW)
        ]
        return (
            len(wall_entries) >= 2
            and NavStrategy.WALL_CW in wall_entries
            and NavStrategy.WALL_CCW in wall_entries
        )

    def _pos_has_line_of_sight(self, origin: Vector2, target_pos: Vector2) -> bool:
        dist = distance(origin, target_pos)
        if dist <= 1.0:
            return True
        angle = find_angle(origin, target_pos)
        dx = math.sin(angle)
        dy = math.cos(angle)
        step = 14.0
        steps = max(1, int(dist / step))
        for i in range(1, steps + 1):
            d = min(dist, i * step)
            if (
                world.solid_at(
                    Vector2(origin.x + dx * d, origin.y + dy * d), ignore=self
                )
                is not None
            ):
                return False
        return True

    def _simulate_wall_route(
        self, strategy: NavStrategy, target_pos: Vector2
    ) -> tuple[bool, int, float]:
        """Run a fast in-memory ghost bot along CW or CCW to see if/how fast it reaches LOS."""
        gpos = self.pos.copy()
        gscale = min(self.scale, 20.0)
        sweep = 1 if strategy is NavStrategy.WALL_CW else -1
        step_dist = 24.0
        max_steps = 140
        contacted = False
        last_wall_ang = find_angle(gpos, target_pos)
        best_dist = distance(gpos, target_pos)

        cmap = world.collision_map
        cw = cmap.width() if cmap is not None else 4800.0
        ch = cmap.height() if cmap is not None else 2700.0
        cx0 = (cmap.pos.x - cw / 2) if cmap is not None else -cw / 2
        cy0 = (cmap.pos.y - ch / 2) if cmap is not None else -ch / 2
        n = self._GRID_DIVISIONS

        visited: dict[tuple[int, int], int] = {}
        cur_cell = (
            max(0, min(n - 1, int((gpos.x - cx0) / cw * n))),
            max(0, min(n - 1, int((gpos.y - cy0) / ch * n))),
        )

        for step_idx in range(1, max_steps + 1):
            wall_ang = self._sense_wall_angle_at(gpos, gscale, directions=12)
            if wall_ang is not None:
                contacted = True
                last_wall_ang = wall_ang
                move_ang = (wall_ang + sweep * (math.pi / 2)) % (2 * math.pi)
                nx = gpos.x + math.sin(move_ang) * step_dist
                ny = gpos.y + math.cos(move_ang) * step_dist
                if world.solid_at(Vector2(nx, ny), ignore=self) is not None:
                    # Concave corner: sweep away from wall
                    found_ang = False
                    for k in range(1, 12):
                        cand = (move_ang + sweep * k * (math.pi / 6)) % (2 * math.pi)
                        tx = gpos.x + math.sin(cand) * step_dist
                        ty = gpos.y + math.cos(cand) * step_dist
                        if world.solid_at(Vector2(tx, ty), ignore=self) is None:
                            move_ang = cand
                            found_ang = True
                            break
                    if not found_ang:
                        return False, step_idx, best_dist
            elif not contacted:
                move_ang = find_angle(gpos, target_pos)
            else:
                move_ang = last_wall_ang

            next_pos = Vector2(
                gpos.x + math.sin(move_ang) * step_dist,
                gpos.y + math.cos(move_ang) * step_dist,
            )
            if world.solid_at(next_pos, ignore=self) is not None:
                next_pos = Vector2(
                    gpos.x + math.sin(move_ang) * (step_dist * 0.4),
                    gpos.y + math.cos(move_ang) * (step_dist * 0.4),
                )
                if world.solid_at(next_pos, ignore=self) is not None:
                    return False, step_idx, best_dist
            gpos = next_pos

            d = distance(gpos, target_pos)
            if d < best_dist:
                best_dist = d
            if d <= 60.0 or (
                step_idx >= 3 and self._pos_has_line_of_sight(gpos, target_pos)
            ):
                return True, step_idx, best_dist

            cell = (
                max(0, min(n - 1, int((gpos.x - cx0) / cw * n))),
                max(0, min(n - 1, int((gpos.y - cy0) / ch * n))),
            )
            if cell != cur_cell:
                visited[cur_cell] = step_idx
                cur_cell = cell
                prev_step = visited.get(cell)
                if prev_step is not None and (step_idx - prev_step) >= 8:
                    return False, step_idx, best_dist

        return False, max_steps, best_dist

    def _start_wall_strategy(
        self, strategy: NavStrategy, desired_angle: float, dist: float
    ) -> None:
        self._nav_strategy = strategy
        self._record_nav_strategy(strategy)
        self._nav_timer = 0.0
        # If we've been alternating CW/CCW, commit longer so we finish circling the block
        if self._is_oscillating():
            self._nav_budget = min(self._MAX_WALL_BUDGET, self._nav_budget * 1.75)
        else:
            self._nav_budget = self._BASE_WALL_BUDGET
        self._wall_start_dist = dist
        self._wall_start_pos.update(self.pos)
        self._wall_contacted = False
        self._last_wall_angle = desired_angle
        self._stuck_count = 0
        self._move_angle = desired_angle

    def _choose_initial_wall_strategy(
        self, desired_angle: float, target_pos: Vector2
    ) -> NavStrategy:
        cw_ok, cw_steps, cw_best = self._simulate_wall_route(
            NavStrategy.WALL_CW, target_pos
        )
        ccw_ok, ccw_steps, ccw_best = self._simulate_wall_route(
            NavStrategy.WALL_CCW, target_pos
        )

        if cw_ok and not ccw_ok:
            chosen = NavStrategy.WALL_CW
        elif ccw_ok and not cw_ok:
            chosen = NavStrategy.WALL_CCW
        elif cw_ok and ccw_ok:
            if cw_steps != ccw_steps:
                chosen = (
                    NavStrategy.WALL_CW
                    if cw_steps < ccw_steps
                    else NavStrategy.WALL_CCW
                )
            else:
                chosen = (
                    NavStrategy.WALL_CW if cw_best <= ccw_best else NavStrategy.WALL_CCW
                )
        else:
            chosen = (
                NavStrategy.WALL_CW if cw_best <= ccw_best else NavStrategy.WALL_CCW
            )

        if self.DEBUG_LOG:
            tag = "CW" if chosen is NavStrategy.WALL_CW else "CCW"
            print(
                f"[BOT SIM t={runtime.elapsed_time:.1f}] "
                f"CW=(ok={int(cw_ok)},st={cw_steps},bd={int(cw_best)}) "
                f"CCW=(ok={int(ccw_ok)},st={ccw_steps},bd={int(ccw_best)}) -> {tag}"
            )
        return chosen

    def _hug_wall_angle(self, desired_angle: float) -> tuple[float, bool]:
        # Sense the actual wall normal around the bot and follow its exact tangent:
        # WALL_CW: tangent = wall_angle + pi/2; WALL_CCW: tangent = wall_angle - pi/2.
        sweep = 1 if self._nav_strategy is NavStrategy.WALL_CW else -1
        wall_angle = self._sense_wall_angle()

        if wall_angle is not None:
            self._wall_contacted = True
            self._last_wall_angle = wall_angle
            tangent = (wall_angle + sweep * (math.pi / 2)) % (2 * math.pi)
            # If the tangent itself is blocked (concave corner), sweep away from the wall
            if not self._is_direction_clear(tangent, self.scale * 0.6):
                step_angle = 2 * math.pi / self._SCAN_DIRECTIONS
                for s in range(1, self._SCAN_DIRECTIONS):
                    cand = (tangent + sweep * s * step_angle) % (2 * math.pi)
                    if self._is_direction_clear(cand, self.scale * 0.6):
                        return cand, False
            return tangent, False

        # Not touching/sensing a wall right now:
        if not self._wall_contacted:
            # Approach the obstacle straight on until we actually reach it
            return desired_angle, True

        # Just rounded a convex corner: pull back toward where the wall was to wrap around it
        return self._last_wall_angle, True

    @classmethod
    def _print_collision_map(cls) -> None:
        if not cls.DEBUG_PRINT_MAP or cls._map_printed or world.collision_map is None:
            return
        cls._map_printed = True
        cmap = world.collision_map
        ow = int(cmap.orig_size.x)
        oh = int(cmap.orig_size.y)
        n = cls._MAP_PRINT_DIVISIONS
        print(f"=== COLLISION MAP ({n}x{n} grid) ===")
        for gy in range(n):
            iy = min(oh - 1, int((gy + 0.5) * oh / n))
            row = "".join(
                (
                    "#"
                    if collision_pixel_is_solid(
                        cmap, min(ow - 1, int((gx + 0.5) * ow / n)), iy
                    )
                    else "."
                )
                for gx in range(n)
            )
            print(f"{gy:03d} {row}")
        print("=== END COLLISION MAP ===")

    def _grid_cell(self) -> tuple[int, int]:
        cmap = world.collision_map
        if cmap is None:
            return (0, 0)
        w = cmap.width()
        h = cmap.height()
        n = self._GRID_DIVISIONS
        gx = max(0, min(n - 1, int((self.pos.x - (cmap.pos.x - w / 2)) / w * n)))
        gy = max(0, min(n - 1, int((self.pos.y - (cmap.pos.y - h / 2)) / h * n)))
        return (gx, gy)

    def _update_visited_cells(self) -> bool:
        """Track 100x100 map grid cells visited while wall-hugging. Returns True if a loop is detected."""
        cell = self._grid_cell()
        if cell == self._current_cell:
            return False
        now = runtime.elapsed_time
        if self._current_cell is not None:
            self._visited_cells[self._current_cell] = now
        self._current_cell = cell
        self._visited_order.append(cell)
        prev_time = self._visited_cells.get(cell)
        return prev_time is not None and (now - prev_time) >= self._LOOP_REVISIT_MIN_AGE

    def _clear_cell_history(self) -> None:
        self._visited_cells.clear()
        self._visited_order.clear()
        self._current_cell = self._grid_cell()
        self._loop_count = 0

    def _log_diag(
        self,
        target_pos: Vector2,
        direct_clear: bool = False,
        wall_side_clear: bool = False,
        reason: str = "",
    ) -> None:
        short = {
            NavStrategy.DIRECT: "DIR",
            NavStrategy.WALL_CW: "CW",
            NavStrategy.WALL_CCW: "CCW",
            NavStrategy.ESCAPE: "ESC",
        }
        hits = (
            "".join(
                ch
                for ch, flag in (
                    ("T", self.last.hit_sides.top),
                    ("B", self.last.hit_sides.bottom),
                    ("L", self.last.hit_sides.left),
                    ("R", self.last.hit_sides.right),
                )
                if flag
            )
            or "-"
        )
        hist = ",".join(short[s] for s in self._nav_history[-4:])
        dist = int(distance(self.pos, target_pos))
        wdist = (
            int(self._wall_start_dist) if math.isfinite(self._wall_start_dist) else -1
        )
        ang = int(math.degrees(self._move_angle) % 360)
        da = int(math.degrees(find_angle(self.pos, target_pos)) % 360)
        los = int(self._has_line_of_sight(target_pos))
        gx, gy = self._grid_cell()
        tag = f" {reason}" if reason else ""
        if self.DEBUG_LOG:
            print(
                f"[BOT t={runtime.elapsed_time:.1f}] {short[self._nav_strategy]}{tag} "
                f"p=({int(self.pos.x)},{int(self.pos.y)}) g=({gx},{gy}) vis={len(self._visited_cells)} "
                f"t=({int(target_pos.x)},{int(target_pos.y)}) "
                f"d={dist}/{wdist} a={ang} da={da} s={int(self.scale)} h={hits} "
                f"dc={int(direct_clear)} los={los} ws={int(wall_side_clear)} "
                f"nt={self._nav_timer:.1f}/{self._nav_budget:.0f} lp={self._loop_count} [{hist}]"
            )

    def _enter_escape(self) -> None:
        self._escape_angle = self._best_escape_angle()
        self._escape_timer = self._ESCAPE_DURATION
        self._nav_strategy = NavStrategy.ESCAPE
        self._record_nav_strategy(NavStrategy.ESCAPE)
        self._stuck_count = 0

    def _update_movement(self, target_pos: Vector2, dt: float) -> None:
        if self._nav_strategy is NavStrategy.ESCAPE:
            self._escape_timer -= dt
            self._move_angle = self._escape_angle
            speed = self.MOVE_SPEED
            self._vel_override.update(
                speed * math.sin(self._move_angle),
                speed * math.cos(self._move_angle),
            )
            self._modified.update(1, 1)
            self._update_scale(self._escape_angle, False)
            if self._escape_timer <= 0.0:
                self._nav_strategy = NavStrategy.DIRECT
            return

        dist = distance(self.pos, target_pos)
        desired_angle = find_angle(self.pos, target_pos)
        lookahead = min(dist, max(self.scale * 1.5, 60.0))
        direct_clear = self._is_direction_clear(desired_angle, lookahead)
        prev_strategy = self._nav_strategy
        change_reason = "chg"

        wall_side_clear = False
        if self._nav_strategy in (NavStrategy.WALL_CW, NavStrategy.WALL_CCW):
            self._dir_timer = 0.0
            self._nav_timer += dt
            loop_detected = self._update_visited_cells()
            full_clear = direct_clear and self._has_line_of_sight(target_pos)
            moved_along_wall = (
                self._nav_timer >= 0.4
                and distance(self.pos, self._wall_start_pos) >= self.scale * 1.2
            )
            reached_other_side = (
                direct_clear
                and moved_along_wall
                and dist < self._wall_start_dist - self.scale * 0.8
            )
            if full_clear or reached_other_side:
                self._nav_strategy = NavStrategy.DIRECT
                if full_clear:
                    self._nav_budget = self._BASE_WALL_BUDGET
                    self._clear_cell_history()
            elif loop_detected:
                if config.DEBUG_PRINT_NAV:
                    path_str = "->".join(
                        f"{x},{y}" for x, y in self._visited_order[-12:]
                    )
                    print(
                        f"[BOT LOOP t={runtime.elapsed_time:.1f}] revisited={self._current_cell} path={path_str}"
                    )
                self._loop_count += 1
                self._visited_cells.clear()
                self._visited_order.clear()
                self._current_cell = self._grid_cell()
                if self._loop_count >= 2:
                    self._enter_escape()
                    change_reason = "loop-esc"
                else:
                    other = (
                        NavStrategy.WALL_CCW
                        if self._nav_strategy is NavStrategy.WALL_CW
                        else NavStrategy.WALL_CW
                    )
                    self._start_wall_strategy(other, desired_angle, dist)
                    change_reason = "loop"
            elif self._nav_timer >= self._nav_budget:
                other = (
                    NavStrategy.WALL_CCW
                    if self._nav_strategy is NavStrategy.WALL_CW
                    else NavStrategy.WALL_CW
                )
                self._start_wall_strategy(other, desired_angle, dist)
                change_reason = "budget"
        elif not direct_clear and not (
            not self._roadmap_path
            and self._target in world.players
            and dist <= (self.scale + self._target.scale) * 2.2
            and self._has_line_of_sight(target_pos)
        ):
            self._dir_timer = 0.0
            chosen = self._choose_initial_wall_strategy(desired_angle, target_pos)
            self._start_wall_strategy(chosen, desired_angle, dist)
        else:
            self._dir_timer += dt
            if self._dir_timer >= 1.0:
                self._clear_cell_history()

        if self._nav_strategy in (NavStrategy.WALL_CW, NavStrategy.WALL_CCW):
            self._move_angle, wall_side_clear = self._hug_wall_angle(desired_angle)
            speed = self.AVOID_SPEED
        elif self._target in world.players and not self._roadmap_path:
            shell_dist = (
                max(self.scale, self.height())
                + max(self._target.scale, self._target.height())
            ) * 0.5
            min_dist = shell_dist + 60.0
            stop_dist = shell_dist + 140.0
            if dist < min_dist:
                away_angle = desired_angle + math.pi
                self._move_angle = (
                    away_angle
                    if self._is_direction_clear(away_angle, self.scale)
                    else self._best_escape_angle()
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

        self._diag_timer += dt
        if self._nav_strategy is not prev_strategy:
            self._log_diag(
                target_pos, direct_clear, wall_side_clear, reason=change_reason
            )
            self._diag_timer = 0.0
        elif self._diag_timer >= self._DIAG_INTERVAL:
            self._log_diag(target_pos, direct_clear, wall_side_clear)
            self._diag_timer = 0.0

        # Physical movement progress check (independent of distance to target)
        if speed > 0:
            self._stuck_timer += dt
            if self._stuck_timer >= self._STUCK_CHECK_INTERVAL:
                if distance(self.pos, self._stuck_anchor) < self.scale * 0.2:
                    self._stuck_count += 1
                    if self._stuck_count >= 2:
                        self._enter_escape()
                    else:
                        other = (
                            NavStrategy.WALL_CCW
                            if self._nav_strategy is NavStrategy.WALL_CW
                            else NavStrategy.WALL_CW
                        )
                        self._start_wall_strategy(other, desired_angle, dist)
                else:
                    self._stuck_count = 0
                self._stuck_anchor.update(self.pos)
                self._stuck_timer = 0.0
        else:
            self._stuck_timer = 0.0
            self._stuck_count = 0
            self._stuck_anchor.update(self.pos)
