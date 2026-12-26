from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

import pygame
from pygame import Vector2

import config
from display import display
from runtime import wasm
from utils import distance
from world import world

from .transformable import Transformable

if TYPE_CHECKING:
    from .bullet import Bullet


class Ground(Transformable):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._image1 = self.image
        self._image3: pygame.Surface | None = None

    def build_collision_array(self) -> None:
        """Build a flat row-major solid byte buffer (w, h, bytearray) with 1=solid, 0=empty."""
        w, h = self.image.get_size()
        raw = pygame.image.tobytes(self.image, "RGB")
        solid = bytearray(
            1 if (r != 255 or g != 255 or b != 255) else 0
            for r, g, b in zip(raw[0::3], raw[1::3], raw[2::3], strict=False)
        )
        self.array = (w, h, solid)

    def world_to_pixel(self, x: float, y: float) -> tuple[int, int] | None:
        """Convert world coordinates (x, y) to collision-image pixel (ix, iy), or None if out of bounds."""
        w = self.width()
        h = self.height()
        dx = x - (self.pos.x - w / 2)
        dy = y - (self.pos.y - h / 2)
        if not (0.0 <= dx < w and 0.0 <= dy < h):
            return None
        ow = int(self.orig_size.x)
        oh = int(self.orig_size.y)
        return int((ow / w) * dx), int((oh / h) * dy)

    def pixel_to_world(self, ix: int, iy: int) -> Vector2:
        """Convert collision-image pixel (ix, iy) center to world coordinates."""
        w = self.width()
        h = self.height()
        ow = int(self.orig_size.x)
        oh = int(self.orig_size.y)
        return Vector2(
            (self.pos.x - w / 2) + (ix + 0.5) * w / ow,
            (self.pos.y - h / 2) + (iy + 0.5) * h / oh,
        )

    def is_solid_at_pixel(self, ix: int, iy: int) -> bool:
        """Return True if collision-image pixel (ix, iy) is in bounds and solid."""
        arr = getattr(self, "array", None)
        if arr is None:
            return False
        ow, oh, sbuf = arr
        if ix < 0 or iy < 0 or ix >= ow or iy >= oh:
            return False
        return sbuf[iy * ow + ix] != 0

    def clear_pixel(self, ix: int, iy: int) -> None:
        """Mark collision-image pixel (ix, iy) as empty."""
        arr = getattr(self, "array", None)
        if arr is None:
            return
        ow, oh, sbuf = arr
        if 0 <= ix < ow and 0 <= iy < oh:
            sbuf[iy * ow + ix] = 0

    def is_solid_at_world(
        self, x: float, y: float, out_of_bounds_solid: bool = True
    ) -> bool:
        """Return True if world position (x, y) is solid (or outside the map when out_of_bounds_solid=True)."""
        pt = self.world_to_pixel(x, y)
        if pt is None:
            return out_of_bounds_solid
        return self.is_solid_at_pixel(pt[0], pt[1])

    def has_clearance(self, pos: Vector2, radius: float) -> bool:
        """Return True if pos has at least `radius` pixels of free terrain in 8 directions."""
        if self.is_solid_at_world(pos.x, pos.y):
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
            if self.is_solid_at_world(pos.x + ox, pos.y + oy):
                return False
        return True

    def has_terrain_los(self, a: Vector2, b: Vector2, step: float = 8.0) -> bool:
        """Fast 1-ray terrain line-of-sight check directly on self.array (zero Vector2 allocations)."""
        arr = getattr(self, "array", None)
        if arr is None:
            return True
        dx_total = b.x - a.x
        dy_total = b.y - a.y
        dist = math.hypot(dx_total, dy_total)
        if dist <= 1.0:
            return True
        ow, oh, sbuf = arr
        w = self.width()
        h = self.height()
        x0 = self.pos.x - w / 2
        y0 = self.pos.y - h / 2
        sx = ow / w
        sy = oh / h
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
        """Fast 3-ray clearance distance check directly on self.array (zero Vector2 allocations)."""
        arr = getattr(self, "array", None)
        if arr is None:
            return max_dist
        ow, oh, sbuf = arr
        w = self.width()
        h = self.height()
        x0 = self.pos.x - w / 2
        y0 = self.pos.y - h / 2
        sx = ow / w
        sy = oh / h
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
        """Fast 1-ray terrain hit point directly on self.array (zero Vector2 allocations in loop)."""
        arr = getattr(self, "array", None)
        if arr is None or steps <= 0:
            return None
        ow, oh, sbuf = arr
        w = self.width()
        h = self.height()
        x0 = self.pos.x - w / 2
        y0 = self.pos.y - h / 2
        sx = ow / w
        sy = oh / h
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

    def find_empty_position(self) -> Vector2:
        random.seed()
        cmap = world.collision_map
        use_fast = cmap is not None and hasattr(cmap, "array")
        while True:
            x = random.randint(int(-self.scale / 2), int(self.scale / 2))
            y = random.randint(
                int(-self.height() / 2), int(self.height() / 2)
            )
            pos = Vector2(x, y)
            if use_fast:
                assert cmap is not None
                if cmap.has_clearance(pos, 18.0) and world.solid_at(pos) is None:
                    return pos
            else:
                found = True
                for i in range(-18, 18):
                    for j in range(-18, 18):
                        if world.solid_at(Vector2(x + i, y + j)):
                            found = False
                            break
                    if not found:
                        break
                if found:
                    return pos

    def destroy(self, x: float, y: float, bullet: Bullet) -> None:
        radius = 7 * bullet.parent.scale / 30
        for item in world.solids:
            if (
                item in world.potential_opponents
                or item is world.man
                or item in world.bots
            ):
                continue

            pt = item.world_to_pixel(x, y)
            if pt is None:
                continue
            imagex, imagey = pt
            scale_x = self.width() / item.orig_size.x
            scale_y = self.height() / item.orig_size.y
            offset_x = int(-scale_x / 2)
            offset_y = int(-scale_y / 2)
            cell_w = max(1, int(scale_x / 2) - offset_x)
            cell_h = max(1, int(scale_y / 2) - offset_y)
            images = [
                img
                for img in (self._image1, self._image3)
                if img is not None
                and not (
                    img == self._image3 and not display.blurring
                )  # image3 being the blur layer; little hacky to speed up when not blurring
            ]

            cleared_cells: list[tuple[int, int]] = []
            for i in range(int(imagex - radius), int(imagex + radius)):
                for j in range(int(imagey - radius), int(imagey + radius)):
                    try:
                        if distance(Vector2(imagex, imagey), Vector2(i, j)) > radius:
                            continue
                        if not item.is_solid_at_pixel(i, j):
                            continue
                        item.clear_pixel(i, j)
                        cleared_cells.append((i, j))
                    except (IndexError, AttributeError):
                        pass

            # Multiply RGB by 170/255 (~1/1.5) to darken destroyed terrain in C
            darken_color = (170, 170, 170)
            for imageq in images:
                for i, j in cleared_cells:
                    rect = pygame.Rect(
                        int(i * scale_x) + offset_x,
                        int(j * scale_y) + offset_y,
                        cell_w,
                        cell_h,
                    )
                    imageq.fill(darken_color, rect, special_flags=pygame.BLEND_RGB_MULT)

            if cleared_cells and world.roadmap is not None:
                world.roadmap.on_terrain_destroyed(x, y, radius * max(scale_x, scale_y))

    def update(self, dt: float = 0.0) -> None:
        # blurring stuff
        if (
            self is world.visual_map and not display.needs_mask
        ):  # more general needed for more fronts#general fixme on thihs point#ie if self in fronts
            if display.blur == display.BLUR_ACTIVE and self._image3 is not None:
                self._image3.set_alpha(display.blur_alpha())
                self.image = self._image3
            elif display.blur == display.BLUR_OFF:
                self.image = self._image1

    def render(self) -> None:
        if self is world.collision_map:
            return
        if (
            self._redraw()
        ):  # we dont want to have to redo scaling images for these big images everytime
            self._image1 = pygame.transform.scale(
                self.original, (int(self.scale), int(self.height()))
            )
            if display.blurring and (not wasm or config.SHOULD_BLUR_ON_WASM):
                self._image3 = self._image1.convert(display.canvas)
                self._image3.set_alpha(100)
            else:
                self._image3 = None
            self.image = (
                self._image1
            )  # just the first time setup#should be done elsewhere fixme

            self.rect = (
                self.image.get_rect()
            )  # can be tabbed, as this only changes if the image changes, ie needs a redraw (FIXME, ie put me everywhere)
        self.rect.center = display.scr_pos(self.pos)
