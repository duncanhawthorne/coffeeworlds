from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import pygame
from pygame import Vector2
from pygame.locals import BLEND_RGB_SUB

from game_state import input_state, runtime, world
from utils import is_black, load_image, scr_pos

from .hit_sides import HitSides
from .rgb_color import RGBColor


@dataclass
class RenderCache:
    prev_scale: float | None = None
    angle_last: float | None = None
    prev_color: RGBColor = field(default_factory=lambda: RGBColor(0, 0, 0))
    tinted_original: pygame.Surface | None = None

    def invalidate(self) -> None:
        self.prev_scale = 0
        self.prev_color = RGBColor(0, 0, 0)


@dataclass
class PreviousState:
    vel: Vector2 = field(default_factory=lambda: Vector2(0.0, 0.0))
    hit_sides: HitSides = field(default_factory=HitSides)
    scale: float = 0.0

    def capture_post_update(self, obj: Base) -> None:
        self.vel.update(obj.vc)
        self.hit_sides.copy_from(obj.hit_sides)


class Base(pygame.sprite.Sprite):
    """Base class defining all the objects"""

    def width(self) -> int | float:
        return self.scale

    def height(self) -> float:
        return self.scale / self.orig_size.x * self.orig_size.y

    def redraw(self) -> bool:
        return self.rescale() or self.recolor() or self.reangle()

    def reangle(self) -> bool:
        result = self.angle != self._render_cache.angle_last
        self._render_cache.angle_last = self.angle
        return result

    def recolor(self) -> bool:
        result = (
            self.parent.color != self._render_cache.prev_color
            or self.parent.color != self.parent._render_cache.prev_color
        )
        self._render_cache.prev_color = self.parent.color
        return result

    def rescale(self) -> bool:
        result = self.scale != self._render_cache.prev_scale
        self._render_cache.prev_scale = self.scale
        return result

    def invalidate_render_cache(self) -> None:
        self._render_cache.invalidate()

    def _check_side_collision(
        self, axis: str, direction: int, side: str, max_frac: int
    ) -> None:
        h = self.height()
        vel = self.vc.x if axis == "x" else self.vc.y
        for frac in range(max_frac + 1):
            step = vel * self.t * (frac / max_frac)
            if axis == "x":
                edge_x = self.pos.x + direction * (self.scale / 2) + step
                points = (
                    Vector2(edge_x, self.pos.y),
                    Vector2(edge_x, self.pos.y - h / 4.0),
                    Vector2(edge_x, self.pos.y + h / 4.0),
                )
            else:
                edge_y = self.pos.y + direction * (h / 2) + step
                points = (
                    Vector2(self.pos.x, edge_y),
                    Vector2(self.pos.x - self.scale / 4.0, edge_y),
                    Vector2(self.pos.x + self.scale / 4.0, edge_y),
                )
            if any(is_black(scr_pos(p)) for p in points):
                self.has_hit = True
                setattr(self.hit_sides, side, True)
                if side == "b":
                    self.jump_count = 0
                if direction * vel >= 0:
                    if axis == "x":
                        self.vc.x *= frac / max_frac
                    else:
                        self.vc.y *= frac / max_frac
                break

        if axis == "x" and direction * self.vc.x >= 0:
            self.pos.x += self.vc.x * self.t
        elif axis == "y" and direction * self.vc.y >= 0:
            self.pos.y += self.vc.y * self.t

    def _push_from_wall_on_grow(
        self, side: str, probe_offset: Vector2, shift: Vector2
    ) -> None:
        if getattr(self.hit_sides, side):
            if not is_black(scr_pos(self.pos + probe_offset)):
                self.pos += shift

    def _make_tinted_surface(self) -> pygame.Surface:
        tinted = self.original.copy()
        self.image2 = self.original2.copy()
        self.image2.fill(self.parent.color.invert(), None, BLEND_RGB_SUB)
        tinted.blit(self.image2, (0, 0))
        return tinted

    def _get_tinted_original(self, recolored: bool) -> pygame.Surface:
        if recolored or self._render_cache.tinted_original is None:
            self._render_cache.tinted_original = self._make_tinted_surface()
        return self._render_cache.tinted_original

    def _pre_physics(self) -> None:
        pass

    def _should_collide(self) -> bool:
        return False

    def _post_collision(self) -> None:
        pass

    def _post_grow(self) -> None:
        pass

    def _prepare_redraw_image(self) -> None:
        pass

    def updatecolor(self) -> None:
        pass

    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        self.parent: Any = (
            self  # by default, so always a parent exists. ultimately means the parent of man is man
        )
        super().__init__()  # call Sprite initializer
        self.original1, rect1 = load_image(limage, None)
        self.original, self.rect = self.original1, rect1
        self.image1 = self.original1.copy()
        self.image = self.image1
        # self.image_subpixel = SubPixelSurface(self.image)

        if limage2 is not None:
            self.original2, _ = load_image(limage2, None)  # for hearts
            self.image2 = self.original2.copy()  # for hearts

        self.orig_size = Vector2(self.rect.width, self.rect.height)
        self.scale: float = self.rect.width
        self.scale_last: float = 0  # so that it will do the first scale

        self.pos = Vector2(0, 0)
        self.vc = Vector2(0.0, 0.0)
        self.v = Vector2(0.0, 0.0)  # velocity supplied
        self.force = Vector2(0.0, 0.0)

        self.angle: float = 0
        self.scale_increment = 0.0

        self.t = 0.2  # time step
        self._mu = 0.1
        self.modified = Vector2(0, 0)

        self.has_hit = True
        self.hit_sides = HitSides()
        self.last = PreviousState()

        self.name: str | int = 0
        self.color = RGBColor(0, 0, 0)
        self._render_cache = RenderCache()

    def update(self) -> None:  # man and otherss
        self._pre_physics()

        self.last.scale = self.scale  # fixme, move to end of update?
        self.scale = self.scale * (100 + self.scale_increment) / 100

        self.scale_difference = self.scale - self.last.scale

        # add forces together
        # variable forces already added in, so these must be adding not absolute!
        if self in world.home or self in world.clones:
            # friction, based on velocity
            self.force.y += -self.vc.y * self._mu / 5  # /10
            if self.last.hit_sides.b == 0:
                self.force.x += -self.vc.x * self._mu
            else:
                # more friction if you are running on the bottom#possible
                self.force.x += -self.vc.x * self._mu

        # calculate new velocity based on acceleration
        self.vc += 2 * self.force * self.t

        # apply non physical absolute velocties
        if self.modified.x == 1:
            self.vc.x = self.v.x
        if self.modified.y == 1:
            self.vc.y = self.v.y

        max_frac = (
            int(max(math.fabs(self.vc.x), math.fabs(self.vc.y)) / 20) + 1
        )  # plus 1 to stop zero division#the faster you go, the more it will stop you going through walls. (can still go through really thin walls though)
        # print max_frac

        input_state.hitter = self
        if self._should_collide():
            self._check_side_collision("x", 1, "r", max_frac)
            self._check_side_collision("x", -1, "l", max_frac)
            self._check_side_collision("y", 1, "b", max_frac)
            self._check_side_collision("y", -1, "t", max_frac)

        else:
            self.pos += self.vc * self.t

        self._post_collision()

        # this could be the thing blocking shooting when you are stuck between walls
        if self in world.home or self in world.clones:
            if (
                self.hit_sides.is_pinched()
            ):  # not perfect, it should check if expanding is going to make it collide, rather than whether t is colliding already
                if self.scale_difference > 0:
                    self.scale = self.last.scale
                    self.scale_difference = 0

        if self.scale_difference > 0:  # so when you shrink, just shrinks to the center
            aspect = self.height() / self.width()
            dy_probe = (self.scale + self.scale_difference) * aspect / 2
            dy_shift = self.scale_difference * aspect / 2
            dx_probe = self.scale + self.scale_difference
            dx_shift = self.scale_difference / 2

            self._push_from_wall_on_grow(
                "b", Vector2(0, -dy_probe), Vector2(0, -dy_shift)
            )
            self._push_from_wall_on_grow(
                "t", Vector2(0, dy_probe), Vector2(0, dy_shift)
            )
            self._push_from_wall_on_grow(
                "l", Vector2(dx_probe, 0), Vector2(dx_shift, 0)
            )
            self._push_from_wall_on_grow(
                "r", Vector2(-dx_probe, 0), Vector2(-dx_shift, 0)
            )

        self._post_grow()

        self.updatecolor()

        self.last.capture_post_update(self)

        # reset
        self.v.update(0, 0)
        self.force.update(0, 0)
        self.modified.update(0, 0)

        self.hit_sides.reset()

    def render(self) -> None:
        if self.redraw() or runtime.while_count <= 10:
            self.image = self.original
            self._prepare_redraw_image()

            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )
            if self.angle != 0:
                self.image = pygame.transform.rotate(
                    self.image, math.degrees(self.angle)
                )

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos)
