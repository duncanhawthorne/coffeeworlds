"""Hybrid 2D navigation roadmap built directly from the destructible collision bitmap.

Architecture overview:
- **Blue super-rectangles** (`super_rects`): Largest obstacle-free convex boxes found on a
  200x200 Chebyshev clearance grid. Open rooms are navigated smoothly via BFS over precomputed
  box adjacency (`_box_adj`) and the Simple Stupid Funnel Algorithm (`_funnel_path`).
- **Tiered waypoint graph** (`waypoints`, `edges`): Corners of super-rectangles, open-space
  safe spots (Tier 1), and corridor-centered fallback spots (Tier 2) connected by planar
  clearance-checked edges, bridged across disconnected shafts with bounded bitmap A*
  (`_fine_astar`), and stitched at dead ends.
- **Fast runtime queries**: A 10x10 spatial hash (`_spatial_edges`) accelerates
  `is_on_network` and `_nearest_network_point`; `_rect_id` gives O(1) box containment lookups;
  `has_terrain_los`, `ray_free_distance`, and `raycast_terrain` read `_solid_buf` directly
  with zero per-step allocations.
- **Destructible terrain**: `on_terrain_destroyed` patches only the blast bounding box in
  `_solid_buf` and adds newly opened local waypoints/shortcut edges.
"""

from __future__ import annotations

import heapq
import math
from typing import TYPE_CHECKING

import pygame
from pygame import Vector2

from utils import collision_pixel_is_solid, distance

if TYPE_CHECKING:
    from components.ground import Ground


class WaypointRoadmap:
    """Clearance-based waypoint graph with A* edge paths, blue convex super-rectangles, and dynamic terrain updates."""

    GRID_SIZE = 100
    RECT_GRID_SIZE = 200  # 2x resolution so smaller blue boxes can be half the size of large ones
    SAFE_DIAMETER = 120.0  # 4x normal player scale (30 * 4)
    FALLBACK_DIAMETER = 18.0  # Option B: tight shafts/tunnels
    PATH_CLEARANCE = 10.0  # Half-width clearance (> MIN_BOT_SCALE/2) so edges don't hug walls/corners
    SAFE_SPACING = 300.0
    FALLBACK_SPACING = 150.0
    EDGE_MAX_DIST = 650.0
    EDGE_NEIGHBORS = 6
    LARGE_SUPER_RECT_CELLS = 6  # Same size as 3x3 on 100x100 grid (~144x81px)
    SMALL_SUPER_RECT_CELLS = 3  # Half the size (~72x40px), still with wall clearance
    SPATIAL_GRID_SIZE = 10

    def __init__(self) -> None:
        self.waypoints: list[Vector2] = []
        self.waypoint_is_safe: list[bool] = []
        # adjacency[i][j] = (cost, [world_points from i to j])
        self.edges: dict[int, dict[int, tuple[float, list[Vector2]]]] = {}
        self._solid: list[list[bool]] = []
        self._clearance: list[list[int]] = []
        self._rect_id: list[list[int]] = []
        self.super_rects: list[tuple[Vector2, Vector2]] = []
        self._rect_corners: list[tuple[int, int, int, int]] = []
        self._box_adj: dict[int, list[tuple[int, Vector2, Vector2]]] = {}
        self._spatial_edges: list[list[list[tuple[int, int]]]] = []
        self._cmap: Ground | None = None
        self._ow = 0
        self._oh = 0
        self._solid_buf: bytes | bytearray = b""
        self._built = False

    def _refresh_solid_buf(self) -> None:
        """Build a fast mutable flat row-major solid byte buffer (1=solid, 0=empty) for both desktop and WASM."""
        assert self._cmap is not None
        self._ow = int(self._cmap.orig_size.x)
        self._oh = int(self._cmap.orig_size.y)
        arr = self._cmap.array
        if isinstance(arr, tuple):
            self._solid_buf = arr[2]
        else:
            self._solid_buf = bytearray((arr.T != 16777215).tobytes())

    def build(self, collision_map: Ground) -> None:
        """Build the 100x100 grid, blue super-rectangles, Tier-1/Tier-2 waypoints, and planar edges."""
        self._cmap = collision_map
        self._refresh_solid_buf()
        self._build_grid()
        self._find_super_rectangles()
        self._place_waypoints()
        self._rebuild_edges()
        self._built = True
        import config

        if config.DEBUG_PRINT_NAV:
            self.print_summary()
            if getattr(config, "DEBUG_VERIFY_ROADMAP", False):
                self.verify_coverage()

    def _cell_to_world(self, gx: int, gy: int) -> Vector2:
        assert self._cmap is not None
        w = self._cmap.width()
        h = self._cmap.height()
        n = self.GRID_SIZE
        x = (self._cmap.pos.x - w / 2) + (gx + 0.5) * w / n
        y = (self._cmap.pos.y - h / 2) + (gy + 0.5) * h / n
        return Vector2(x, y)

    def _world_to_cell(self, pos: Vector2) -> tuple[int, int]:
        assert self._cmap is not None
        w = self._cmap.width()
        h = self._cmap.height()
        n = self.GRID_SIZE
        gx = max(0, min(n - 1, int((pos.x - (self._cmap.pos.x - w / 2)) / w * n)))
        gy = max(0, min(n - 1, int((pos.y - (self._cmap.pos.y - h / 2)) / h * n)))
        return gx, gy

    def _cell_is_solid(self, gx: int, gy: int) -> bool:
        n = self.GRID_SIZE
        ix = min(self._ow - 1, int((gx + 0.5) * self._ow / n))
        iy = min(self._oh - 1, int((gy + 0.5) * self._oh / n))
        return self._solid_buf[iy * self._ow + ix] != 0

    def _build_grid(self) -> None:
        """Build the coarse 100x100 solid grid and 2-pass Chebyshev distance transform (clearance)."""
        n = self.GRID_SIZE
        self._solid = [
            [self._cell_is_solid(gx, gy) for gx in range(n)] for gy in range(n)
        ]
        # 2-pass Chebyshev distance transform from solid cells
        inf = n * 2
        clr = [[0 if self._solid[gy][gx] else inf for gx in range(n)] for gy in range(n)]
        for gy in range(n):
            for gx in range(n):
                if clr[gy][gx] == 0:
                    continue
                best = clr[gy][gx]
                if gy > 0:
                    best = min(best, clr[gy - 1][gx] + 1)
                    if gx > 0:
                        best = min(best, clr[gy - 1][gx - 1] + 1)
                    if gx < n - 1:
                        best = min(best, clr[gy - 1][gx + 1] + 1)
                if gx > 0:
                    best = min(best, clr[gy][gx - 1] + 1)
                clr[gy][gx] = best
        for gy in range(n - 1, -1, -1):
            for gx in range(n - 1, -1, -1):
                if clr[gy][gx] == 0:
                    continue
                best = clr[gy][gx]
                if gy < n - 1:
                    best = min(best, clr[gy + 1][gx] + 1)
                    if gx > 0:
                        best = min(best, clr[gy + 1][gx - 1] + 1)
                    if gx < n - 1:
                        best = min(best, clr[gy + 1][gx + 1] + 1)
                if gx < n - 1:
                    best = min(best, clr[gy][gx + 1] + 1)
                clr[gy][gx] = best
        self._clearance = clr

    def _world_to_rect_cell(self, pos: Vector2) -> tuple[int, int]:
        assert self._cmap is not None
        w = self._cmap.width()
        h = self._cmap.height()
        rn = self.RECT_GRID_SIZE
        gx = max(0, min(rn - 1, int((pos.x - (self._cmap.pos.x - w / 2)) / w * rn)))
        gy = max(0, min(rn - 1, int((pos.y - (self._cmap.pos.y - h / 2)) / h * rn)))
        return gx, gy

    def _find_super_rectangles(self) -> None:
        """Find large and half-size smaller convex obstacle-free blue rectangles with wall clearance."""
        assert self._cmap is not None
        rn = self.RECT_GRID_SIZE
        ow = int(self._cmap.orig_size.x)
        oh = int(self._cmap.orig_size.y)

        # Build 200x200 clearance grid so smaller blue boxes have exact wall clearance
        inf = rn * 2
        sbuf = self._solid_buf
        clr = [
            [
                0
                if sbuf[min(oh - 1, int((gy + 0.5) * oh / rn)) * ow + min(ow - 1, int((gx + 0.5) * ow / rn))]
                else inf
                for gx in range(rn)
            ]
            for gy in range(rn)
        ]
        for gy in range(rn):
            row = clr[gy]
            prev = clr[gy - 1] if gy > 0 else None
            for gx in range(rn):
                if row[gx] == 0:
                    continue
                best = row[gx]
                if gx > 0:
                    best = min(best, row[gx - 1] + 1)
                if prev is not None:
                    best = min(best, prev[gx] + 1)
                    if gx > 0:
                        best = min(best, prev[gx - 1] + 1)
                    if gx < rn - 1:
                        best = min(best, prev[gx + 1] + 1)
                row[gx] = best
        for gy in range(rn - 1, -1, -1):
            row = clr[gy]
            nxt = clr[gy + 1] if gy < rn - 1 else None
            for gx in range(rn - 1, -1, -1):
                if row[gx] == 0:
                    continue
                best = row[gx]
                if gx < rn - 1:
                    best = min(best, row[gx + 1] + 1)
                if nxt is not None:
                    best = min(best, nxt[gx] + 1)
                    if gx > 0:
                        best = min(best, nxt[gx - 1] + 1)
                    if gx < rn - 1:
                        best = min(best, nxt[gx + 1] + 1)
                row[gx] = best

        self._rect_id = [[-1 for _ in range(rn)] for _ in range(rn)]
        self.super_rects = []
        # Require clearance >= 2 cells on 200x200 grid (~27-48px) so every box stays clear of all walls
        covered = [[clr[gy][gx] < 2 for gx in range(rn)] for gy in range(rn)]

        w = self._cmap.width()
        h = self._cmap.height()
        wx0 = self._cmap.pos.x - w / 2
        wy0 = self._cmap.pos.y - h / 2

        # Pass 1: Large blue boxes (6x6+), Pass 2: Half-size smaller blue boxes (3x3+)
        for min_side, min_clr in (
            (self.LARGE_SUPER_RECT_CELLS, 3),
            (self.SMALL_SUPER_RECT_CELLS, 2),
        ):
            seeds: list[tuple[int, int, int]] = []
            for gy in range(rn):
                row = clr[gy]
                cov_row = covered[gy]
                for gx in range(rn):
                    if not cov_row[gx] and row[gx] >= min_clr:
                        seeds.append((row[gx], gx, gy))
            seeds.sort(key=lambda item: item[0], reverse=True)

            for _, sx, sy in seeds:
                if covered[sy][sx]:
                    continue
                x0 = x1 = sx
                y0 = y1 = sy
                grew = True
                while grew:
                    grew = False
                    if x0 > 0 and all(not covered[y][x0 - 1] for y in range(y0, y1 + 1)):
                        x0 -= 1
                        grew = True
                    if x1 < rn - 1 and all(not covered[y][x1 + 1] for y in range(y0, y1 + 1)):
                        x1 += 1
                        grew = True
                    if y0 > 0 and all(not covered[y0 - 1][x] for x in range(x0, x1 + 1)):
                        y0 -= 1
                        grew = True
                    if y1 < rn - 1 and all(not covered[y1 + 1][x] for x in range(x0, x1 + 1)):
                        y1 += 1
                        grew = True

                if (x1 - x0 + 1) < min_side or (y1 - y0 + 1) < min_side:
                    continue

                rid = len(self.super_rects)
                for y in range(y0, y1 + 1):
                    cov_row = covered[y]
                    rid_row = self._rect_id[y]
                    for x in range(x0, x1 + 1):
                        cov_row[x] = True
                        rid_row[x] = rid

                tl = Vector2(wx0 + x0 * w / rn, wy0 + y0 * h / rn)
                br = Vector2(wx0 + (x1 + 1) * w / rn, wy0 + (y1 + 1) * h / rn)
                self.super_rects.append((tl, br))

        # Precompute adjacency list of touching blue boxes with oriented (left, right) portals
        num_rects = len(self.super_rects)
        self._box_adj = {r: [] for r in range(num_rects)}
        for r1 in range(num_rects):
            for r2 in range(r1 + 1, num_rects):
                portal = self._shared_portal(r1, r2)
                if portal is not None:
                    p_left, p_right = portal
                    self._box_adj[r1].append((r2, p_left, p_right))
                    self._box_adj[r2].append((r1, p_right, p_left))

    def _place_waypoints(self) -> None:
        """Place rectangle-corner nodes, Tier-1 open-space safe nodes, and Tier-2 corridor nodes."""
        assert self._cmap is not None
        n = self.GRID_SIZE
        cell_w = self._cmap.width() / n
        safe_cells = max(2, int(math.ceil((self.SAFE_DIAMETER / 2) / cell_w)))

        self.waypoints = []
        self.waypoint_is_safe = []
        self._rect_corners = []

        # 0. Starting waypoints at the 4 corners of each blue super-rectangle (deduplicated)
        def _get_or_add_corner(pt: Vector2) -> int:
            for idx, existing in enumerate(self.waypoints):
                if distance(pt, existing) < 4.0:
                    return idx
            idx = len(self.waypoints)
            self.waypoints.append(pt.copy())
            self.waypoint_is_safe.append(False)
            return idx

        for tl, br in self.super_rects:
            tr = Vector2(br.x, tl.y)
            bl = Vector2(tl.x, br.y)
            self._rect_corners.append(
                (
                    _get_or_add_corner(tl),
                    _get_or_add_corner(tr),
                    _get_or_add_corner(br),
                    _get_or_add_corner(bl),
                )
            )

        # Tier 1: Safe spots strictly OUTSIDE blue rectangles, highest clearance first
        rn = self.RECT_GRID_SIZE
        safe_candidates: list[tuple[int, int, int]] = []
        for gy in range(n):
            ry = min(rn - 1, gy * rn // n)
            for gx in range(n):
                rx = min(rn - 1, gx * rn // n)
                if self._rect_id[ry][rx] >= 0:
                    continue
                c = self._clearance[gy][gx]
                if c >= safe_cells:
                    safe_candidates.append((c, gx, gy))
        safe_candidates.sort(key=lambda item: item[0], reverse=True)

        for _, gx, gy in safe_candidates:
            pos = self._cell_to_world(gx, gy)
            if all(distance(pos, wp) >= self.SAFE_SPACING for wp in self.waypoints):
                self.waypoints.append(pos)
                self.waypoint_is_safe.append(True)

        # Tier 2 (Option B): Fallback waypoints in narrow shafts/tunnels strictly OUTSIDE blue rectangles
        ow = int(self._cmap.orig_size.x)
        oh = int(self._cmap.orig_size.y)
        w = self._cmap.width()
        h = self._cmap.height()
        x0 = self._cmap.pos.x - w / 2
        y0 = self._cmap.pos.y - h / 2

        sbuf = self._solid_buf
        fallback_candidates: list[tuple[int, int, int]] = []
        for iy in range(1, oh - 1, 4):
            coarse_y = min(n - 1, iy * n // oh)
            rect_y = min(rn - 1, iy * rn // oh)
            rid_row = self._rect_id[rect_y]
            clr_row = self._clearance[coarse_y]
            row_off = iy * ow
            for ix in range(1, ow - 1, 4):
                rect_x = min(rn - 1, ix * rn // ow)
                coarse_x = min(n - 1, ix * n // ow)
                if rid_row[rect_x] >= 0 or clr_row[coarse_x] >= safe_cells:
                    continue
                if sbuf[row_off + ix]:
                    continue
                open_nbrs = (
                    (not sbuf[row_off - ow + ix])
                    + (not sbuf[row_off + ow + ix])
                    + (not sbuf[row_off + ix - 1])
                    + (not sbuf[row_off + ix + 1])
                )
                if open_nbrs >= 2:
                    fallback_candidates.append((open_nbrs, ix, iy))
        fallback_candidates.sort(key=lambda item: item[0], reverse=True)

        pre_spacing_sq = (self.FALLBACK_SPACING * 0.75) ** 2
        spacing_sq = self.FALLBACK_SPACING ** 2
        scale_x = w / ow
        scale_y = h / oh
        for _, ix, iy in fallback_candidates:
            px = x0 + (ix + 0.5) * scale_x
            py = y0 + (iy + 0.5) * scale_y
            # Fast squared-distance rejection before expensive corridor centering
            too_close = False
            for wp in self.waypoints:
                dx = px - wp.x
                dy = py - wp.y
                if dx * dx + dy * dy < pre_spacing_sq:
                    too_close = True
                    break
            if too_close:
                continue
            pos = self._center_in_corridor(Vector2(px, py))
            if not self._pos_has_clearance(pos, self.PATH_CLEARANCE):
                continue
            if all(
                (pos.x - wp.x) ** 2 + (pos.y - wp.y) ** 2 >= spacing_sq
                for wp in self.waypoints
            ):
                self.waypoints.append(pos)
                self.waypoint_is_safe.append(False)

    def _world_pos_is_solid(self, pos: Vector2) -> bool:
        assert self._cmap is not None
        w = self._cmap.width()
        h = self._cmap.height()
        dx = pos.x - (self._cmap.pos.x - w / 2)
        dy = pos.y - (self._cmap.pos.y - h / 2)
        if not (0 <= dx < w and 0 <= dy < h):
            return True
        ix = int((self._ow / w) * dx)
        iy = int((self._oh / h) * dy)
        return self._solid_buf[iy * self._ow + ix] != 0

    def _pos_has_clearance(self, pos: Vector2, radius: float) -> bool:
        """Return True if pos has at least `radius` pixels of free space in 8 directions."""
        if self._world_pos_is_solid(pos):
            return False
        diag = radius * 0.7071
        for ox, oy in (
            (radius, 0.0),
            (-radius, 0.0),
            (0.0, radius),
            (0.0, -radius),
            (diag, diag),
            (diag, -diag),
            (-diag, diag),
            (-diag, -diag),
        ):
            if self._world_pos_is_solid(Vector2(pos.x + ox, pos.y + oy)):
                return False
        return True

    def _center_in_corridor(self, pos: Vector2) -> Vector2:
        """Nudge a waypoint away from nearby walls/roof/floor into the center of a narrow corridor."""
        p = pos.copy()
        max_probe = 32.0
        for _ in range(3):
            left = right = up = down = max_probe
            for d in range(4, int(max_probe) + 1, 4):
                if left == max_probe and self._world_pos_is_solid(Vector2(p.x - d, p.y)):
                    left = float(d)
                if right == max_probe and self._world_pos_is_solid(Vector2(p.x + d, p.y)):
                    right = float(d)
                if up == max_probe and self._world_pos_is_solid(Vector2(p.x, p.y - d)):
                    up = float(d)
                if down == max_probe and self._world_pos_is_solid(Vector2(p.x, p.y + d)):
                    down = float(d)
            nx = p.x + (right - left) * 0.4
            ny = p.y + (down - up) * 0.4
            cand = Vector2(nx, ny)
            if not self._world_pos_is_solid(cand):
                p = cand
        return p

    def has_terrain_los(self, a: Vector2, b: Vector2, step: float = 8.0) -> bool:
        """Fast 1-ray terrain line-of-sight check directly on _solid_buf (zero Vector2 allocations)."""
        if not self._built or self._cmap is None:
            return True
        dx_total = b.x - a.x
        dy_total = b.y - a.y
        dist = math.hypot(dx_total, dy_total)
        if dist <= 1.0:
            return True
        w = self._cmap.width()
        h = self._cmap.height()
        x0 = self._cmap.pos.x - w / 2
        y0 = self._cmap.pos.y - h / 2
        sx = self._ow / w
        sy = self._oh / h
        ow = self._ow
        sbuf = self._solid_buf
        steps = max(1, int(dist / step))
        inv_steps = 1.0 / steps
        dx = dx_total * inv_steps
        dy = dy_total * inv_steps
        ax = a.x - x0
        ay = a.y - y0
        for i in range(1, steps + 1):
            cx = ax + dx * i
            cy = ay + dy * i
            if not (0.0 <= cx < w and 0.0 <= cy < h):
                return False
            if sbuf[int(cy * sy) * ow + int(cx * sx)]:
                return False
        return True

    def ray_free_distance(
        self,
        origin: Vector2,
        angle: float,
        max_dist: float,
        half_w: float,
        step: float,
    ) -> float:
        """Fast 3-ray clearance distance check directly on _solid_buf (zero Vector2 allocations)."""
        if not self._built or self._cmap is None:
            return max_dist
        w = self._cmap.width()
        h = self._cmap.height()
        x0 = self._cmap.pos.x - w / 2
        y0 = self._cmap.pos.y - h / 2
        sx = self._ow / w
        sy = self._oh / h
        ow = self._ow
        sbuf = self._solid_buf
        steps = max(1, int(max_dist / step))
        dx = math.sin(angle)
        dy = math.cos(angle)
        px = dy * half_w
        py = -dx * half_w
        ox = origin.x - x0
        oy = origin.y - y0
        cleared = 0.0
        for i in range(steps + 1):
            d = min(max_dist, i * step)
            total = d + half_w
            cx = ox + dx * total
            cy = oy + dy * total
            for tx, ty in ((cx, cy), (cx + px, cy + py), (cx - px, cy - py)):
                if not (0.0 <= tx < w and 0.0 <= ty < h):
                    return cleared
                if sbuf[int(ty * sy) * ow + int(tx * sx)]:
                    return cleared
            cleared = d
        return max_dist

    def raycast_terrain(
        self,
        start: Vector2,
        angle: float,
        steps: int,
        step_size: float = 5.0,
    ) -> Vector2 | None:
        """Fast 1-ray terrain hit point directly on _solid_buf (zero Vector2 allocations in loop)."""
        if not self._built or self._cmap is None or steps <= 0:
            return None
        w = self._cmap.width()
        h = self._cmap.height()
        x0 = self._cmap.pos.x - w / 2
        y0 = self._cmap.pos.y - h / 2
        sx = self._ow / w
        sy = self._oh / h
        ow = self._ow
        sbuf = self._solid_buf
        dx = math.sin(angle) * step_size
        dy = math.cos(angle) * step_size
        ox = start.x - x0
        oy = start.y - y0
        for i in range(steps):
            cx = ox + dx * i
            cy = oy + dy * i
            if not (0.0 <= cx < w and 0.0 <= cy < h):
                return Vector2(x0 + cx, y0 + cy)
            if sbuf[int(cy * sy) * ow + int(cx * sx)]:
                return Vector2(x0 + cx, y0 + cy)
        return None

    def _line_clear_grid(self, a: Vector2, b: Vector2) -> bool:
        """Pixel-accurate 3-ray clearance check (zero Vector2 allocations in inner loop)."""
        assert self._cmap is not None
        dist = distance(a, b)
        if dist <= 1.0:
            return True
        w = self._cmap.width()
        h = self._cmap.height()
        x0 = self._cmap.pos.x - w / 2
        y0 = self._cmap.pos.y - h / 2
        sx = self._ow / w
        sy = self._oh / h
        ow = self._ow
        sbuf = self._solid_buf

        steps = max(1, int(dist / 10.0))
        dx = (b.x - a.x) / steps
        dy = (b.y - a.y) / steps
        px = -(b.y - a.y) / dist * self.PATH_CLEARANCE
        py = (b.x - a.x) / dist * self.PATH_CLEARANCE
        ax = a.x - x0
        ay = a.y - y0
        for i in range(1, steps):
            cx = ax + dx * i
            cy = ay + dy * i
            for tx, ty in ((cx, cy), (cx + px, cy + py), (cx - px, cy - py)):
                if not (0.0 <= tx < w and 0.0 <= ty < h):
                    return False
                if sbuf[int(ty * sy) * ow + int(tx * sx)]:
                    return False
        return True

    @staticmethod
    def _segments_intersect(
        a1: Vector2, a2: Vector2, b1: Vector2, b2: Vector2
    ) -> bool:
        def cross(o: Vector2, p: Vector2, q: Vector2) -> float:
            return (p.x - o.x) * (q.y - o.y) - (p.y - o.y) * (q.x - o.x)

        d1 = cross(a1, a2, b1)
        d2 = cross(a1, a2, b2)
        d3 = cross(b1, b2, a1)
        d4 = cross(b1, b2, a2)
        return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and (
            (d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)
        )

    @staticmethod
    def _point_too_close_to_segment(
        a: Vector2, b: Vector2, p: Vector2, margin: float
    ) -> bool:
        ab = b - a
        ab_len_sq = ab.length_squared()
        if ab_len_sq <= 1e-6:
            return False
        t = (p - a).dot(ab) / ab_len_sq
        if t <= 0.05 or t >= 0.95:
            return False
        proj = a + ab * t
        return p.distance_squared_to(proj) < margin * margin

    def _fine_world_to_cell(self, pos: Vector2) -> tuple[int, int]:
        assert self._cmap is not None
        w = self._cmap.width()
        h = self._cmap.height()
        ow = int(self._cmap.orig_size.x)
        oh = int(self._cmap.orig_size.y)
        ix = max(0, min(ow - 1, int((pos.x - (self._cmap.pos.x - w / 2)) / w * ow)))
        iy = max(0, min(oh - 1, int((pos.y - (self._cmap.pos.y - h / 2)) / h * oh)))
        return ix, iy

    def _fine_cell_to_world(self, ix: int, iy: int) -> Vector2:
        assert self._cmap is not None
        w = self._cmap.width()
        h = self._cmap.height()
        ow = int(self._cmap.orig_size.x)
        oh = int(self._cmap.orig_size.y)
        return Vector2(
            (self._cmap.pos.x - w / 2) + (ix + 0.5) * w / ow,
            (self._cmap.pos.y - h / 2) + (iy + 0.5) * h / oh,
        )

    def _fine_cell_has_clearance(
        self, ix: int, iy: int, rx: int, ry: int, ow: int, oh: int
    ) -> bool:
        """Return True if bitmap pixel (ix, iy) has free clearance of (rx, ry) pixels around it."""
        sbuf = self._solid_buf
        if sbuf[iy * ow + ix]:
            return False
        drx = max(1, int(rx * 0.7071))
        dry = max(1, int(ry * 0.7071))
        for ox, oy in (
            (rx, 0),
            (-rx, 0),
            (0, ry),
            (0, -ry),
            (drx, dry),
            (drx, -dry),
            (-drx, dry),
            (-drx, -dry),
        ):
            nx = ix + ox
            ny = iy + oy
            if not (0 <= nx < ow and 0 <= ny < oh) or sbuf[ny * ow + nx]:
                return False
        return True

    def _fine_astar(self, start: Vector2, goal: Vector2) -> list[Vector2] | None:
        """Bounded clearance-aware A* directly on the native collision bitmap."""
        assert self._cmap is not None
        ow = self._ow
        oh = self._oh
        sbuf = self._solid_buf
        rx = max(1, int(math.ceil(self.PATH_CLEARANCE * ow / self._cmap.width())))
        ry = max(1, int(math.ceil(self.PATH_CLEARANCE * oh / self._cmap.height())))
        sg = self._fine_world_to_cell(start)
        gg = self._fine_world_to_cell(goal)
        if sbuf[sg[1] * ow + sg[0]] or sbuf[gg[1] * ow + gg[0]]:
            return None

        step = 2
        sg = (sg[0] // step * step, sg[1] // step * step)
        gg = (gg[0] // step * step, gg[1] // step * step)
        open_heap: list[tuple[float, float, tuple[int, int]]] = [
            (math.hypot(gg[0] - sg[0], gg[1] - sg[1]), 0.0, sg)
        ]
        came_from: dict[tuple[int, int], tuple[int, int]] = {}
        g_score: dict[tuple[int, int], float] = {sg: 0.0}
        clearance_cache: dict[tuple[int, int], bool] = {sg: True, gg: True}
        expanded = 0
        neighbors = (
            (step, 0, float(step)),
            (-step, 0, float(step)),
            (0, step, float(step)),
            (0, -step, float(step)),
            (step, step, 1.414 * step),
            (step, -step, 1.414 * step),
            (-step, step, 1.414 * step),
            (-step, -step, 1.414 * step),
        )
        while open_heap and expanded < 4000:
            _, cur_g, cur = heapq.heappop(open_heap)
            if cur == gg:
                cells = [cur]
                while cur in came_from:
                    cur = came_from[cur]
                    cells.append(cur)
                cells.reverse()
                pts = [start.copy()]
                pts.extend(self._fine_cell_to_world(cx, cy) for cx, cy in cells[1:-1])
                pts.append(goal.copy())
                out = [pts[0]]
                idx = 0
                while idx < len(pts) - 1:
                    far = len(pts) - 1
                    while far > idx + 1 and not self._line_clear_grid(pts[idx], pts[far]):
                        far -= 1
                    out.append(pts[far])
                    idx = far
                return out
            if cur_g > g_score.get(cur, float("inf")):
                continue
            expanded += 1
            cx, cy = cur
            for dx, dy, step_cost in neighbors:
                nx, ny = cx + dx, cy + dy
                if not (0 <= nx < ow and 0 <= ny < oh):
                    continue
                nxt = (nx, ny)
                ok = clearance_cache.get(nxt)
                if ok is None:
                    ok = self._fine_cell_has_clearance(nx, ny, rx, ry, ow, oh)
                    clearance_cache[nxt] = ok
                if not ok:
                    continue
                if dx != 0 and dy != 0 and (
                    sbuf[cy * ow + nx] or sbuf[ny * ow + cx]
                ):
                    continue
                ng = cur_g + step_cost
                if ng < g_score.get(nxt, float("inf")):
                    g_score[nxt] = ng
                    came_from[nxt] = cur
                    h = math.hypot(gg[0] - nx, gg[1] - ny)
                    heapq.heappush(open_heap, (ng + h, ng, nxt))
        return None

    def _connected_components(self) -> list[list[int]]:
        """Return graph connected components sorted largest-first (used to bridge isolated shafts)."""
        visited: set[int] = set()
        components: list[list[int]] = []
        for i in range(len(self.waypoints)):
            if i in visited:
                continue
            comp: list[int] = []
            stack = [i]
            visited.add(i)
            while stack:
                cur = stack.pop()
                comp.append(cur)
                for nxt in self.edges.get(cur, ()):
                    if nxt not in visited:
                        visited.add(nxt)
                        stack.append(nxt)
            comp.sort()
            components.append(comp)
        components.sort(key=len, reverse=True)
        return components

    def _bridge_disconnected_components(self) -> None:
        """Bridge disconnected shaft/tunnel components by promoting A* corner bends to real waypoints."""
        failed_pairs: set[tuple[int, int]] = set()
        for _ in range(60):
            comps = self._connected_components()
            if len(comps) <= 1:
                break
            best_pair: tuple[float, int, int] | None = None
            for comp in comps[1:]:
                comp_set = set(comp)
                for u in comp:
                    for v in range(len(self.waypoints)):
                        if v in comp_set:
                            continue
                        pair = (min(u, v), max(u, v))
                        if pair in failed_pairs:
                            continue
                        d = distance(self.waypoints[u], self.waypoints[v])
                        if d <= 400.0 and (best_pair is None or d < best_pair[0]):
                            best_pair = (d, u, v)
            if best_pair is None:
                break
            _, u, v = best_pair
            path = self._fine_astar(self.waypoints[u], self.waypoints[v])
            if path is None or len(path) < 2:
                failed_pairs.add((min(u, v), max(u, v)))
                continue
            chain = [u]
            for pt in path[1:-1]:
                new_idx = len(self.waypoints)
                self.waypoints.append(self._center_in_corridor(pt))
                self.waypoint_is_safe.append(False)
                self.edges[new_idx] = {}
                chain.append(new_idx)
            chain.append(v)
            for k in range(len(chain) - 1):
                a_idx, b_idx = chain[k], chain[k + 1]
                a, b = self.waypoints[a_idx], self.waypoints[b_idx]
                d = distance(a, b)
                self.edges[a_idx][b_idx] = (d, [a.copy(), b.copy()])
                self.edges[b_idx][a_idx] = (d, [b.copy(), a.copy()])

    def _connect_rectangle_edges(self, accepted: list[tuple[int, int]]) -> None:
        """Connect the 4 perimeter edges of each blue rectangle, plus touching rectangles."""
        for i_tl, i_tr, i_br, i_bl in self._rect_corners:
            for u, v in ((i_tl, i_tr), (i_tr, i_br), (i_br, i_bl), (i_bl, i_tl)):
                if v not in self.edges[u]:
                    a, b = self.waypoints[u], self.waypoints[v]
                    d = distance(a, b)
                    self.edges[u][v] = (d, [a.copy(), b.copy()])
                    self.edges[v][u] = (d, [b.copy(), a.copy()])
                    accepted.append((min(u, v), max(u, v)))

        # Connect contiguous blue rectangles via their closest pair of corners
        rn = self.RECT_GRID_SIZE
        touching_pairs: set[tuple[int, int]] = set()
        for gy in range(rn):
            row = self._rect_id[gy]
            for gx in range(rn):
                r1 = row[gx]
                if r1 < 0:
                    continue
                if gx + 1 < rn:
                    r2 = row[gx + 1]
                    if r2 >= 0 and r2 != r1:
                        touching_pairs.add((min(r1, r2), max(r1, r2)))
                if gy + 1 < rn:
                    r2 = self._rect_id[gy + 1][gx]
                    if r2 >= 0 and r2 != r1:
                        touching_pairs.add((min(r1, r2), max(r1, r2)))

        for r1, r2 in touching_pairs:
            c1 = self._rect_corners[r1]
            c2 = self._rect_corners[r2]
            if any(u in c2 for u in c1):
                continue
            best: tuple[float, int, int] | None = None
            for u in c1:
                for v in c2:
                    d = distance(self.waypoints[u], self.waypoints[v])
                    if best is None or d < best[0]:
                        best = (d, u, v)
            if best is not None:
                d, u, v = best
                if v not in self.edges[u] and self._line_clear_grid(
                    self.waypoints[u], self.waypoints[v]
                ):
                    a, b = self.waypoints[u], self.waypoints[v]
                    self.edges[u][v] = (d, [a.copy(), b.copy()])
                    self.edges[v][u] = (d, [b.copy(), a.copy()])
                    accepted.append((min(u, v), max(u, v)))

    def _rebuild_edges(self) -> None:
        """Connect rectangle perimeters first, then planar LOS edges (shortest first)."""
        n = len(self.waypoints)
        self.edges = {i: {} for i in range(n)}
        accepted: list[tuple[int, int]] = []
        self._connect_rectangle_edges(accepted)
        candidates: list[tuple[float, int, int]] = []
        max_dist_sq = self.EDGE_MAX_DIST * self.EDGE_MAX_DIST
        wps = self.waypoints
        for i in range(n):
            wi = wps[i]
            wix, wiy = wi.x, wi.y
            edges_i = self.edges[i]
            for j in range(i + 1, n):
                if j in edges_i:
                    continue
                wj = wps[j]
                dx = wj.x - wix
                dy = wj.y - wiy
                dsq = dx * dx + dy * dy
                if dsq <= max_dist_sq and self._line_clear_grid(wi, wj):
                    candidates.append((math.sqrt(dsq), i, j))
        candidates.sort(key=lambda item: item[0])

        accepted_boxes: list[tuple[int, int, float, float, float, float]] = [
            (
                u,
                v,
                min(wps[u].x, wps[v].x),
                max(wps[u].x, wps[v].x),
                min(wps[u].y, wps[v].y),
                max(wps[u].y, wps[v].y),
            )
            for u, v in accepted
        ]
        wp_margins = [
            (self.SAFE_DIAMETER if self.waypoint_is_safe[k] else self.FALLBACK_DIAMETER)
            * 0.45
            for k in range(n)
        ]

        for d, i, j in candidates:
            if (
                len(self.edges[i]) >= self.EDGE_NEIGHBORS
                and len(self.edges[j]) >= self.EDGE_NEIGHBORS
            ):
                continue
            a = wps[i]
            b = wps[j]
            min_x = a.x if a.x < b.x else b.x
            max_x = b.x if a.x < b.x else a.x
            min_y = a.y if a.y < b.y else b.y
            max_y = b.y if a.y < b.y else a.y

            too_close = False
            for k in range(n):
                if k == i or k == j:
                    continue
                m = wp_margins[k]
                wk = wps[k]
                if (
                    min_x - m <= wk.x <= max_x + m
                    and min_y - m <= wk.y <= max_y + m
                    and self._point_too_close_to_segment(a, b, wk, m)
                ):
                    too_close = True
                    break
            if too_close:
                continue

            intersects = False
            for u, v, umin_x, umax_x, umin_y, umax_y in accepted_boxes:
                if u == i or u == j or v == i or v == j:
                    continue
                if max_x < umin_x or min_x > umax_x or max_y < umin_y or min_y > umax_y:
                    continue
                if self._segments_intersect(a, b, wps[u], wps[v]):
                    intersects = True
                    break
            if intersects:
                continue

            pts = [a.copy(), b.copy()]
            self.edges[i][j] = (d, pts)
            self.edges[j][i] = (d, [b.copy(), a.copy()])
            accepted.append((i, j))
            accepted_boxes.append((i, j, min_x, max_x, min_y, max_y))

        self._bridge_disconnected_components()
        self._stitch_dead_ends()
        self._rebuild_spatial_hash()

    def _spatial_cell_coords(self, x: float, y: float) -> tuple[int, int]:
        assert self._cmap is not None
        w = self._cmap.width()
        h = self._cmap.height()
        s = self.SPATIAL_GRID_SIZE
        cx = max(0, min(s - 1, int((x - (self._cmap.pos.x - w / 2)) / w * s)))
        cy = max(0, min(s - 1, int((y - (self._cmap.pos.y - h / 2)) / h * s)))
        return cx, cy

    def _add_edge_to_spatial_hash(self, i: int, j: int) -> None:
        if not self._spatial_edges:
            return
        pair = (min(i, j), max(i, j))
        a = self.waypoints[pair[0]]
        b = self.waypoints[pair[1]]
        cx0, cy0 = self._spatial_cell_coords(min(a.x, b.x), min(a.y, b.y))
        cx1, cy1 = self._spatial_cell_coords(max(a.x, b.x), max(a.y, b.y))
        for cy in range(cy0, cy1 + 1):
            row = self._spatial_edges[cy]
            for cx in range(cx0, cx1 + 1):
                row[cx].append(pair)

    def _rebuild_spatial_hash(self) -> None:
        """Bucket all edges (and isolated nodes) into a 10x10 grid for fast local network queries."""
        s = self.SPATIAL_GRID_SIZE
        self._spatial_edges = [[[] for _ in range(s)] for _ in range(s)]
        seen_pairs: set[tuple[int, int]] = set()
        for i, nbrs in self.edges.items():
            if not nbrs:
                self._add_edge_to_spatial_hash(i, i)
                continue
            for j in nbrs:
                pair = (min(i, j), max(i, j))
                if pair not in seen_pairs:
                    seen_pairs.add(pair)
                    self._add_edge_to_spatial_hash(pair[0], pair[1])

    def _stitch_dead_ends(self) -> None:
        """Connect degree-1 dead-end waypoints to nearby waypoints that aren't already close in the graph."""
        initial_n = len(self.waypoints)
        for u in range(initial_n):
            if len(self.edges.get(u, ())) != 1:
                continue
            near_graph = {u}
            frontier = {u}
            for _ in range(8):
                nxt_frontier: set[int] = set()
                for node in frontier:
                    for nbr in self.edges.get(node, ()):
                        if nbr not in near_graph:
                            near_graph.add(nbr)
                            nxt_frontier.add(nbr)
                frontier = nxt_frontier
                if not frontier:
                    break

            candidates: list[tuple[float, int]] = []
            for v in range(len(self.waypoints)):
                if v in near_graph:
                    continue
                d = distance(self.waypoints[u], self.waypoints[v])
                if d <= 500.0:
                    candidates.append((d, v))
            candidates.sort(key=lambda item: item[0])

            for _, v in candidates[:6]:
                path = self._fine_astar(self.waypoints[u], self.waypoints[v])
                if path is None or len(path) < 2:
                    continue
                path_len = sum(
                    distance(path[k], path[k + 1]) for k in range(len(path) - 1)
                )
                if path_len > 700.0:
                    continue

                chain = [u]
                for pt in path[1:-1]:
                    new_idx = len(self.waypoints)
                    self.waypoints.append(self._center_in_corridor(pt))
                    self.waypoint_is_safe.append(False)
                    self.edges[new_idx] = {}
                    chain.append(new_idx)
                chain.append(v)
                for k in range(len(chain) - 1):
                    a_idx, b_idx = chain[k], chain[k + 1]
                    a, b = self.waypoints[a_idx], self.waypoints[b_idx]
                    d = distance(a, b)
                    self.edges[a_idx][b_idx] = (d, [a.copy(), b.copy()])
                    self.edges[b_idx][a_idx] = (d, [b.copy(), a.copy()])
                break

    def on_terrain_destroyed(self, world_x: float, world_y: float, radius: float) -> None:
        """Locally update solid pixels in the blast box and add any new shortcut edges nearby."""
        if not self._built or self._cmap is None:
            return
        w = self._cmap.width()
        h = self._cmap.height()
        x0 = self._cmap.pos.x - w / 2
        y0 = self._cmap.pos.y - h / 2
        ow, oh = self._ow, self._oh

        # 1. Update only the blast bounding box in _solid_buf (no full-map copy)
        if not isinstance(self._cmap.array, tuple):
            ix0 = max(0, int((world_x - radius - x0) * ow / w) - 1)
            ix1 = min(ow - 1, int((world_x + radius - x0) * ow / w) + 1)
            iy0 = max(0, int((world_y - radius - y0) * oh / h) - 1)
            iy1 = min(oh - 1, int((world_y + radius - y0) * oh / h) + 1)
            arr = self._cmap.array
            sbuf = self._solid_buf
            for iy in range(iy0, iy1 + 1):
                row_off = iy * ow
                for ix in range(ix0, ix1 + 1):
                    sbuf[row_off + ix] = 1 if arr[ix, iy] != 16777215 else 0

        # 2. Check if a new waypoint fits in the destroyed space and can link into the network
        center = Vector2(world_x, world_y)
        search_r = radius + self.EDGE_MAX_DIST * 0.6
        local_wps = [
            i for i, wp in enumerate(self.waypoints) if distance(wp, center) <= search_r
        ]
        cand = self._center_in_corridor(center)
        if self._pos_has_clearance(cand, self.PATH_CLEARANCE) and all(
            distance(cand, self.waypoints[i]) >= self.FALLBACK_SPACING * 0.4
            for i in local_wps
        ):
            visible_nbrs: list[tuple[float, int]] = []
            for i in local_wps:
                d = distance(cand, self.waypoints[i])
                if d <= self.EDGE_MAX_DIST and self._line_clear_grid(
                    cand, self.waypoints[i]
                ):
                    visible_nbrs.append((d, i))
            if visible_nbrs:
                visible_nbrs.sort(key=lambda item: item[0])
                new_idx = len(self.waypoints)
                self.waypoints.append(cand)
                self.waypoint_is_safe.append(False)
                self.edges[new_idx] = {}
                for d, i in visible_nbrs[: self.EDGE_NEIGHBORS]:
                    a = self.waypoints[i]
                    self.edges[new_idx][i] = (d, [cand.copy(), a.copy()])
                    self.edges[i][new_idx] = (d, [a.copy(), cand.copy()])
                    self._add_edge_to_spatial_hash(new_idx, i)
                local_wps.append(new_idx)

        # 3. Check only waypoints near the blast for newly opened straight-line shortcuts
        for idx_a in range(len(local_wps)):
            i = local_wps[idx_a]
            a = self.waypoints[i]
            for idx_b in range(idx_a + 1, len(local_wps)):
                j = local_wps[idx_b]
                if j in self.edges[i]:
                    continue
                b = self.waypoints[j]
                d = distance(a, b)
                if d <= self.EDGE_MAX_DIST and self._line_clear_grid(a, b):
                    self.edges[i][j] = (d, [a.copy(), b.copy()])
                    self.edges[j][i] = (d, [b.copy(), a.copy()])
                    self._add_edge_to_spatial_hash(i, j)

    def is_on_network(self, pos: Vector2, tolerance: float = 28.0) -> bool:
        """Return True if pos is inside any blue super-rectangle or within tolerance of a black edge/node."""
        if not self._built:
            return True
        if self._rects_containing(pos):
            return True
        tol_sq = tolerance * tolerance
        cx0, cy0 = self._spatial_cell_coords(pos.x - tolerance, pos.y - tolerance)
        cx1, cy1 = self._spatial_cell_coords(pos.x + tolerance, pos.y + tolerance)
        seen_pairs: set[tuple[int, int]] = set()
        for cy in range(cy0, cy1 + 1):
            row = self._spatial_edges[cy]
            for cx in range(cx0, cx1 + 1):
                for pair in row[cx]:
                    if pair in seen_pairs:
                        continue
                    seen_pairs.add(pair)
                    i, j = pair
                    a = self.waypoints[i]
                    if i == j:
                        if pos.distance_squared_to(a) <= tol_sq:
                            return True
                    else:
                        proj = self._closest_point_on_segment(a, self.waypoints[j], pos)
                        if pos.distance_squared_to(proj) <= tol_sq:
                            return True
        return False

    def _rects_containing(self, pos: Vector2, margin: float = 4.0) -> set[int]:
        """Return indices of all blue super-rectangles containing pos (O(1) via _rect_id grid)."""
        if not self.super_rects or self._cmap is None:
            return set()
        rx0, ry0 = self._world_to_rect_cell(Vector2(pos.x - margin, pos.y - margin))
        rx1, ry1 = self._world_to_rect_cell(Vector2(pos.x + margin, pos.y + margin))
        candidates: set[int] = set()
        for ry in range(ry0, ry1 + 1):
            row = self._rect_id[ry]
            for rx in range(rx0, rx1 + 1):
                rid = row[rx]
                if rid >= 0:
                    candidates.add(rid)
        result: set[int] = set()
        px, py = pos.x, pos.y
        for rid in candidates:
            tl, br = self.super_rects[rid]
            if tl.x - margin <= px <= br.x + margin and tl.y - margin <= py <= br.y + margin:
                result.add(rid)
        return result

    def _nearest_network_point(self, pos: Vector2) -> tuple[Vector2, int, int] | None:
        """Find the closest point on the waypoint network (nodes or edges) with clear LOS to pos."""
        if not self.waypoints or self._cmap is None:
            return None

        best_los: tuple[float, Vector2, int, int] | None = None
        best_any: tuple[float, Vector2, int, int] | None = None

        s = self.SPATIAL_GRID_SIZE
        cx0, cy0 = self._spatial_cell_coords(pos.x, pos.y)
        min_cell_dim = min(self._cmap.width() / s, self._cmap.height() / s)
        seen_pairs: set[tuple[int, int]] = set()

        for ring in range(s):
            y_lo = max(0, cy0 - ring)
            y_hi = min(s - 1, cy0 + ring)
            x_lo = max(0, cx0 - ring)
            x_hi = min(s - 1, cx0 + ring)

            for cy in range(y_lo, y_hi + 1):
                row = self._spatial_edges[cy]
                for cx in range(x_lo, x_hi + 1):
                    if ring > 0 and x_lo < cx < x_hi and y_lo < cy < y_hi:
                        continue
                    for pair in row[cx]:
                        if pair in seen_pairs:
                            continue
                        seen_pairs.add(pair)
                        i, j = pair
                        a = self.waypoints[i]
                        if i == j:
                            proj = a.copy()
                        else:
                            proj = self._closest_point_on_segment(a, self.waypoints[j], pos)
                        d = distance(pos, proj)
                        if best_any is None or d < best_any[0]:
                            best_any = (d, proj, i, j)
                        if (best_los is None or d < best_los[0]) and self._line_clear_grid(
                            pos, proj
                        ):
                            best_los = (d, proj, i, j)

            # Any edge in ring + 1 is at least ring * min_cell_dim away from pos
            if best_los is not None and ring >= 1 and best_los[0] <= ring * min_cell_dim:
                break

        chosen = best_los if best_los is not None else best_any
        if chosen is None:
            return None
        return chosen[1], chosen[2], chosen[3]

    def _shared_portal(
        self, r1: int, r2: int
    ) -> tuple[Vector2, Vector2] | None:
        """Return the oriented (left, right) shared border segment between two touching blue boxes, or None."""
        tl1, br1 = self.super_rects[r1]
        tl2, br2 = self.super_rects[r2]
        eps = 4.0
        p1: Vector2 | None = None
        p2: Vector2 | None = None

        if abs(br1.x - tl2.x) <= eps or abs(br2.x - tl1.x) <= eps:
            x = br1.x if abs(br1.x - tl2.x) <= eps else tl1.x
            y_min = max(tl1.y, tl2.y)
            y_max = min(br1.y, br2.y)
            if y_max > y_min + 1.0:
                p1 = Vector2(x, y_min)
                p2 = Vector2(x, y_max)
        elif abs(br1.y - tl2.y) <= eps or abs(br2.y - tl1.y) <= eps:
            y = br1.y if abs(br1.y - tl2.y) <= eps else tl1.y
            x_min = max(tl1.x, tl2.x)
            x_max = min(br1.x, br2.x)
            if x_max > x_min + 1.0:
                p1 = Vector2(x_min, y)
                p2 = Vector2(x_max, y)

        if p1 is None or p2 is None:
            return None

        # Orient (left, right) relative to movement from center of r1 to center of r2
        c1 = (tl1 + br1) * 0.5
        c2 = (tl2 + br2) * 0.5
        cross = (c2.x - c1.x) * (p1.y - c1.y) - (c2.y - c1.y) * (p1.x - c1.x)
        # In screen/world coords (y down): cross < 0 means p1 is to the left of c1->c2
        return (p1, p2) if cross <= 0 else (p2, p1)

    def _find_box_chain_portals(
        self, start_rects: set[int], end_rects: set[int]
    ) -> list[tuple[Vector2, Vector2]] | None:
        """BFS over precomputed blue super-rectangle adjacency, returning oriented portals."""
        from collections import deque

        queue: deque[tuple[int, list[tuple[Vector2, Vector2]]]] = deque(
            (r, []) for r in start_rects
        )
        visited = set(start_rects)
        while queue:
            cur, portals = queue.popleft()
            if cur in end_rects:
                return portals
            if len(portals) >= 7:
                continue
            for nxt, p_left, p_right in self._box_adj.get(cur, ()):
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append((nxt, [*portals, (p_left, p_right)]))
        return None

    @staticmethod
    def _funnel_path(
        start: Vector2, goal: Vector2, portals: list[tuple[Vector2, Vector2]]
    ) -> list[Vector2]:
        """Simple Stupid Funnel Algorithm (SSFA) through a sequence of oriented (left, right) portals."""
        def triarea2(a: Vector2, b: Vector2, c: Vector2) -> float:
            return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)

        pts: list[tuple[Vector2, Vector2]] = [*portals, (goal, goal)]
        out: list[Vector2] = [start.copy()]
        apex = start
        left_pt = start
        right_pt = start
        apex_idx = 0
        left_idx = 0
        right_idx = 0

        i = 0
        while i < len(pts):
            left, right = pts[i]

            # Update right side of funnel
            if triarea2(apex, right_pt, right) <= 0.0:
                if apex == right_pt or triarea2(apex, left_pt, right) > 0.0:
                    right_pt = right
                    right_idx = i
                else:
                    out.append(left_pt.copy())
                    apex = left_pt
                    apex_idx = left_idx
                    left_pt = apex
                    right_pt = apex
                    left_idx = apex_idx
                    right_idx = apex_idx
                    i = apex_idx + 1
                    continue

            # Update left side of funnel
            if triarea2(apex, left_pt, left) >= 0.0:
                if apex == left_pt or triarea2(apex, right_pt, left) < 0.0:
                    left_pt = left
                    left_idx = i
                else:
                    out.append(right_pt.copy())
                    apex = right_pt
                    apex_idx = right_idx
                    left_pt = apex
                    right_pt = apex
                    left_idx = apex_idx
                    right_idx = apex_idx
                    i = apex_idx + 1
                    continue

            i += 1

        if distance(out[-1], goal) > 1.0:
            out.append(goal.copy())
        return out

    def _shortcut_super_rectangles(self, pts: list[Vector2]) -> list[Vector2]:
        """Cut straight across any single blue box or funnel through a contiguous chain of blue boxes."""
        if len(pts) <= 2 or not self.super_rects:
            return pts
        out = [pts[0]]
        idx = 0
        while idx < len(pts) - 1:
            rects_a = self._rects_containing(pts[idx])
            if rects_a:
                # 1. Same single blue box => direct straight line
                far = len(pts) - 1
                while far > idx + 1:
                    if rects_a & self._rects_containing(pts[far]):
                        break
                    far -= 1
                if far > idx + 1:
                    out.append(pts[far])
                    idx = far
                    continue

                # 2. Contiguous chain of blue boxes => Funnel Algorithm through shared borders
                funneled = False
                for cand_far in range(len(pts) - 1, idx + 1, -1):
                    rects_b = self._rects_containing(pts[cand_far])
                    if not rects_b:
                        continue
                    portals = self._find_box_chain_portals(rects_a, rects_b)
                    if portals:
                        sub = self._funnel_path(pts[idx], pts[cand_far], portals)
                        out.extend(sub[1:])
                        idx = cand_far
                        funneled = True
                        break
                if funneled:
                    continue

            out.append(pts[idx + 1])
            idx += 1
        return out

    def find_path(
        self,
        start: Vector2,
        goal: Vector2,
        penalized_points: list[Vector2] | None = None,
    ) -> list[Vector2]:
        """Snap start and goal onto the closest LOS network points (nodes or edges), run A*, and funnel blue boxes."""
        if not self._built or not self.waypoints:
            return []

        start_rects = self._rects_containing(start)
        goal_rects = self._rects_containing(goal)

        # Direct straight line if both start and goal are in the same convex blue box
        if start_rects & goal_rects:
            return [goal.copy()]

        # Direct funnel if start and goal are connected by a contiguous chain of blue boxes
        if start_rects and goal_rects:
            portals = self._find_box_chain_portals(start_rects, goal_rects)
            if portals:
                sub = self._funnel_path(start, goal, portals)
                return sub[1:] if len(sub) > 1 else [goal.copy()]

        entry = self._nearest_network_point(start)
        exit_pt_info = self._nearest_network_point(goal)
        if entry is None or exit_pt_info is None:
            return []

        entry_pt, su, sv = entry
        exit_pt, gu, gv = exit_pt_info

        # Same edge shortcut: travel directly along the shared edge
        if (su == gu and sv == gv) or (su == gv and sv == gu):
            pts = [start.copy(), entry_pt.copy(), exit_pt.copy()]
            smoothed = self._shortcut_super_rectangles(pts)
            return smoothed[1:] if len(smoothed) > 1 else [exit_pt.copy()]

        # Penalize nodes near recently stuck waypoints so replanning tries an alternate route
        penalized_nodes: set[int] = set()
        if penalized_points:
            pen_r_sq = 50.0 * 50.0
            for idx, wp in enumerate(self.waypoints):
                for pp in penalized_points:
                    if wp.distance_squared_to(pp) <= pen_r_sq:
                        penalized_nodes.add(idx)
                        break

        start_id = -1
        goal_id = -2

        def _pos_of(node_id: int) -> Vector2:
            if node_id == start_id:
                return entry_pt
            if node_id == goal_id:
                return exit_pt
            return self.waypoints[node_id]

        open_heap: list[tuple[float, float, int]] = [
            (distance(entry_pt, exit_pt), 0.0, start_id)
        ]
        came_from: dict[int, int] = {}
        g_score: dict[int, float] = {start_id: 0.0}

        while open_heap:
            _, cur_g, cur = heapq.heappop(open_heap)
            if cur == goal_id:
                node_chain = [cur]
                while cur in came_from:
                    cur = came_from[cur]
                    node_chain.append(cur)
                node_chain.reverse()

                path: list[Vector2] = [start.copy()]
                for nid in node_chain:
                    pt = _pos_of(nid)
                    if distance(path[-1], pt) > 2.0:
                        path.append(pt.copy())
                smoothed = self._shortcut_super_rectangles(path)
                return smoothed[1:] if len(smoothed) > 1 else [exit_pt.copy()]

            if cur_g > g_score.get(cur, float("inf")):
                continue

            if cur == start_id:
                nbrs_iter: list[tuple[int, float]] = [
                    (su, distance(entry_pt, self.waypoints[su]))
                ]
                if sv != su:
                    nbrs_iter.append((sv, distance(entry_pt, self.waypoints[sv])))
            else:
                nbrs_iter = [
                    (nxt, edge_cost)
                    for nxt, (edge_cost, _) in self.edges.get(cur, {}).items()
                ]
                if cur == gu or cur == gv:
                    nbrs_iter.append((goal_id, distance(self.waypoints[cur], exit_pt)))

            for nxt, edge_cost in nbrs_iter:
                if penalized_nodes and (cur in penalized_nodes or nxt in penalized_nodes):
                    edge_cost = edge_cost * 4.0 + 600.0
                ng = cur_g + edge_cost
                if ng < g_score.get(nxt, float("inf")):
                    g_score[nxt] = ng
                    came_from[nxt] = cur
                    h = distance(_pos_of(nxt), exit_pt)
                    heapq.heappush(open_heap, (ng + h, ng, nxt))
        return []

    def print_summary(self) -> None:
        """Print a compact summary of waypoints, edges, super-rectangles, and connected components."""
        n = len(self.waypoints)
        safe_count = sum(1 for s in self.waypoint_is_safe if s)
        edge_count = sum(len(nbrs) for nbrs in self.edges.values()) // 2
        components = self._connected_components()

        print(
            f"=== ROADMAP: {n} wps ({safe_count} safe, {n - safe_count} fallback), "
            f"{edge_count} edges, {len(self.super_rects)} super-rects, {len(components)} components ==="
        )
        for ci, comp in enumerate(components):
            print(f"  comp[{ci}] len={len(comp)}: {comp}")
        for ri, (tl, br) in enumerate(self.super_rects):
            print(
                f"  rect[{ri:02d}] tl=({int(tl.x)},{int(tl.y)}) br=({int(br.x)},{int(br.y)})"
            )
        for i, (wp, is_safe) in enumerate(
            zip(self.waypoints, self.waypoint_is_safe, strict=False)
        ):
            gx, gy = self._world_to_cell(wp)
            kind = "S" if is_safe else "F"
            nbrs = sorted(self.edges.get(i, ()))
            print(
                f"  wp[{i:02d}] {kind} p=({int(wp.x)},{int(wp.y)}) g=({gx},{gy}) -> {nbrs}"
            )
        print("=== END ROADMAP ===")

    @staticmethod
    def _closest_point_on_segment(a: Vector2, b: Vector2, p: Vector2) -> Vector2:
        ab = b - a
        ab_len_sq = ab.length_squared()
        if ab_len_sq <= 1e-6:
            return a.copy()
        t = max(0.0, min(1.0, (p - a).dot(ab) / ab_len_sq))
        return a + ab * t

    def verify_coverage(self, sample_step: float = 20.0) -> None:
        """Test whether every passable point on the map has clear LOS to a blue box, waypoint, or edge."""
        assert self._cmap is not None
        w = self._cmap.width()
        h = self._cmap.height()
        x0 = self._cmap.pos.x - w / 2
        y0 = self._cmap.pos.y - h / 2

        # Collect unique edges as (a, b, mid_x, mid_y, half_len) for fast proximity filtering
        edge_list: list[tuple[Vector2, Vector2, float, float, float]] = []
        seen_pairs: set[tuple[int, int]] = set()
        for i, nbrs in self.edges.items():
            for j in nbrs:
                pair = (min(i, j), max(i, j))
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                a = self.waypoints[i]
                b = self.waypoints[j]
                edge_list.append(
                    (a, b, (a.x + b.x) * 0.5, (a.y + b.y) * 0.5, distance(a, b) * 0.5)
                )

        total = 0
        covered = 0
        failures: list[tuple[Vector2, int, float]] = []
        max_check_r = 500.0
        max_check_r_sq = max_check_r * max_check_r

        y = y0 + sample_step * 0.5
        while y < y0 + h:
            x = x0 + sample_step * 0.5
            while x < x0 + w:
                pos = Vector2(x, y)
                if not self._pos_has_clearance(pos, self.PATH_CLEARANCE):
                    x += sample_step
                    continue
                total += 1
                rx, ry = self._world_to_rect_cell(pos)
                if self._rect_id[ry][rx] >= 0:
                    covered += 1
                    x += sample_step
                    continue

                # 1. Check nearby waypoints (closest first)
                near_wps: list[tuple[float, int]] = []
                best_wp_d = float("inf")
                best_wp_i = -1
                for i, wp in enumerate(self.waypoints):
                    dx = x - wp.x
                    dy = y - wp.y
                    dsq = dx * dx + dy * dy
                    if dsq < best_wp_d:
                        best_wp_d = dsq
                        best_wp_i = i
                    if dsq <= max_check_r_sq:
                        near_wps.append((dsq, i))
                near_wps.sort(key=lambda item: item[0])

                is_covered = False
                for _, wi in near_wps[:12]:
                    if self._line_clear_grid(pos, self.waypoints[wi]):
                        is_covered = True
                        break

                # 2. If no waypoint had direct LOS, check closest point on nearby edges
                if not is_covered:
                    for a, b, mx, my, half_len in edge_list:
                        if abs(x - mx) > half_len + max_check_r or abs(y - my) > half_len + max_check_r:
                            continue
                        proj = self._closest_point_on_segment(a, b, pos)
                        if distance(pos, proj) <= max_check_r and self._line_clear_grid(pos, proj):
                            is_covered = True
                            break

                if is_covered:
                    covered += 1
                else:
                    failures.append((pos, best_wp_i, math.sqrt(best_wp_d)))
                x += sample_step
            y += sample_step

        pct = (covered / total * 100.0) if total else 100.0
        print(
            f"=== COVERAGE TEST (step={int(sample_step)}px): "
            f"{covered}/{total} ({pct:.1f}%) covered, {len(failures)} failures ==="
        )
        for pos, wi, d in failures[:60]:
            gx, gy = self._world_to_cell(pos)
            print(
                f"  FAIL p=({int(pos.x)},{int(pos.y)}) g=({gx},{gy}) "
                f"nearest=wp[{wi}] d={int(d)}"
            )
        if len(failures) > 60:
            print(f"  ... and {len(failures) - 60} more failures")
        print("=== END COVERAGE TEST ===")

    def draw_debug(self, surface: pygame.Surface) -> None:
        """Draw blue super-rectangle outlines, black thick lines for paths, and black circles for waypoints."""
        if not self._built:
            return
        from display import display

        blue = (0, 100, 255)
        for tl, br in self.super_rects:
            stl = display.scr_pos(tl)
            sbr = display.scr_pos(br)
            rect = pygame.Rect(
                int(stl.x),
                int(stl.y),
                max(1, int(sbr.x - stl.x)),
                max(1, int(sbr.y - stl.y)),
            )
            pygame.draw.rect(surface, blue, rect, 3)

        black = (0, 0, 0)
        drawn_pairs: set[tuple[int, int]] = set()
        for i, nbrs in self.edges.items():
            for j, (_, pts) in nbrs.items():
                pair = (min(i, j), max(i, j))
                if pair in drawn_pairs or len(pts) < 2:
                    continue
                drawn_pairs.add(pair)
                screen_pts = [display.scr_pos(p) for p in pts]
                pygame.draw.lines(surface, black, False, screen_pts, 4)

        for wp, is_safe in zip(self.waypoints, self.waypoint_is_safe, strict=False):
            sp = display.scr_pos(wp)
            radius = int((self.SAFE_DIAMETER if is_safe else self.FALLBACK_DIAMETER) / 2)
            pygame.draw.circle(surface, black, (int(sp.x), int(sp.y)), radius, 3)
            pygame.draw.circle(surface, black, (int(sp.x), int(sp.y)), 4)

        # Draw each bot's active planned path in red (bot -> network entry -> edges/blue boxes -> target)
        from world import world

        red = (220, 30, 30)
        for bot in world.bots:
            if not bot._roadmap_path:
                continue
            screen_pts = [display.scr_pos(bot.pos)] + [
                display.scr_pos(p) for p in bot._roadmap_path
            ]
            if len(screen_pts) >= 2:
                pygame.draw.lines(surface, red, False, screen_pts, 5)
            for sp in screen_pts[1:]:
                pygame.draw.circle(surface, red, (int(sp.x), int(sp.y)), 6)
