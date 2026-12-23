from __future__ import annotations

import math
import pygame
from pygame import Vector2
from pygame.locals import BLEND_RGB_SUB
from typing import Any

from display import display
from runtime import runtime
from input_handler import input_state
from utils import load_image
from world import world
from .hit_sides import HitSides
from .previous_state import PreviousState
from .render_cache import RenderCache
from .rgb_color import RGBColor


class Base(pygame.sprite.Sprite):
    """Base class defining all the objects"""

    TIME_STEP = 0.2  # time step
    FRICTION = 0.1
    GROUND_FRICTION_MULTIPLIER = 1.0  # more friction if you are running on the bottom

    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        self.parent: Any = self  # by default, so always a parent exists. ultimately means the parent of man is man
        super().__init__()  # call Sprite initializer
        self.original, self.rect = load_image(image_path, None)
        self.image = self.original.copy()

        if secondary_image_path is not None:
            self._secondary_original, _ = load_image(secondary_image_path, None)

        self.orig_size = Vector2(self.rect.width, self.rect.height)
        self.scale: float = self.rect.width

        self.pos = Vector2(0, 0)
        self._vel = Vector2(0.0, 0.0)
        self._vel_override = Vector2(0.0, 0.0)
        self._force = Vector2(0.0, 0.0)

        self._angle: float = 0
        self._scale_increment = 0.0
        self._modified = Vector2(0, 0)

        self._hit_sides = HitSides()
        self._last_hit_object: Any = None
        self.last = PreviousState()

        self.name: str | None = None
        self._color = RGBColor(0, 0, 0)
        self._render_cache = RenderCache()

    def width(self) -> int | float:
        return self.scale

    def height(self) -> float:
        return self.scale / self.orig_size.x * self.orig_size.y

    def _redraw(self) -> bool:
        return self._rescale() | self._recolor() | self._reangle()

    def _reangle(self) -> bool:
        result = self._angle != self._render_cache.prev_angle
        self._render_cache.prev_angle = self._angle
        return result

    def _recolor(self) -> bool:
        result = (
            self.parent._color != self._render_cache.prev_color
            or self.parent._color != self.parent._render_cache.prev_color
        )
        self._render_cache.prev_color = self.parent._color
        return result

    def _rescale(self) -> bool:
        result = self.scale != self._render_cache.prev_scale
        self._render_cache.prev_scale = self.scale
        return result

    def invalidate_render_cache(self) -> None:
        self._render_cache.invalidate()

    def _check_side_collision(
        self, axis: str, direction: int, side: str, max_frac: int
    ) -> None:
        h = self.height()
        vel = self._vel.x if axis == "x" else self._vel.y
        for frac in range(max_frac + 1):
            step = vel * self.TIME_STEP * (frac / max_frac)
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
            hit = next(
                (
                    obj
                    for p in points
                    if (obj := world.solid_at(p, ignore=self)) is not None
                ),
                None,
            )
            if hit is not None:
                self._last_hit_object = hit
                setattr(self._hit_sides, side, True)
                if side == "b":
                    self._jump_count = 0
                if direction * vel >= 0:
                    if axis == "x":
                        self._vel.x *= frac / max_frac
                    else:
                        self._vel.y *= frac / max_frac
                break

        if axis == "x" and direction * self._vel.x >= 0:
            self.pos.x += self._vel.x * self.TIME_STEP
        elif axis == "y" and direction * self._vel.y >= 0:
            self.pos.y += self._vel.y * self.TIME_STEP

    def _push_from_wall_on_grow(
        self, side: str, probe_offset: Vector2, shift: Vector2
    ) -> None:
        if getattr(self._hit_sides, side):
            if not world.solid_at(self.pos + probe_offset, ignore=self):
                self.pos += shift

    def _make_tinted_surface(self) -> pygame.Surface:
        tinted = self.original.copy()
        overlay = self._secondary_original.copy()
        overlay.fill(self.parent._color.invert(), None, BLEND_RGB_SUB)
        tinted.blit(overlay, (0, 0))
        return tinted

    def _get_tinted_original(self, recolored: bool) -> pygame.Surface:
        if recolored or self._render_cache.tinted_original is None:
            self._render_cache.tinted_original = self._make_tinted_surface()
        return self._render_cache.tinted_original

    def _apply_forces(self) -> None:
        pass

    def _pre_physics(self) -> None:
        pass

    def _should_collide(self) -> bool:
        return False

    def _post_collision(self) -> None:
        pass

    def _post_grow(self, scale_difference: float) -> None:
        pass

    def _prepare_redraw_image(self) -> None:
        pass

    def _update_color(self) -> None:
        pass

    def update(self) -> None:  # man and otherss
        self._apply_forces()
        self._pre_physics()

        self.last.scale = self.scale  # fixme, move to end of update?
        self.scale = self.scale * (100 + self._scale_increment) / 100

        scale_difference = self.scale - self.last.scale

        # add forces together
        # variable forces already added in, so these must be adding not absolute!
        if self in world.man_and_bots or self in world.clones:
            # friction, based on velocity
            self._force.y += -self._vel.y * self.FRICTION / 5  # /10
            x_friction = (
                self.FRICTION * self.GROUND_FRICTION_MULTIPLIER
                if self.last.hit_sides.b
                else self.FRICTION
            )
            self._force.x += -self._vel.x * x_friction

        # calculate new velocity based on acceleration
        self._vel += 2 * self._force * self.TIME_STEP

        # apply non-physical absolute velocities
        if self._modified.x == 1:
            self._vel.x = self._vel_override.x
        if self._modified.y == 1:
            self._vel.y = self._vel_override.y

        max_frac = (
            int(max(abs(self._vel.x), abs(self._vel.y)) / 20) + 1
        )  # plus 1 to stop zero division#the faster you go, the more it will stop you going through walls. (can still go through really thin walls though)
        # print max_frac

        if self._should_collide():
            self._check_side_collision("x", 1, "r", max_frac)
            self._check_side_collision("x", -1, "l", max_frac)
            self._check_side_collision("y", 1, "b", max_frac)
            self._check_side_collision("y", -1, "t", max_frac)

        else:
            self.pos += self._vel * self.TIME_STEP

        self._post_collision()

        # this could be the thing blocking shooting when you are stuck between walls
        if (
            (self in world.man_and_bots or self in world.clones)
            and self._hit_sides.is_pinched()
            and scale_difference > 0
        ):  # not perfect, it should check if expanding is going to make it collide, rather than whether t is colliding already
            self.scale = self.last.scale
            scale_difference = 0

        if scale_difference > 0:  # so when you shrink, just shrinks to the center
            aspect = self.height() / self.width()
            dy_probe = (self.scale + scale_difference) * aspect / 2
            dy_shift = scale_difference * aspect / 2
            dx_probe = self.scale + scale_difference
            dx_shift = scale_difference / 2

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

        self._post_grow(scale_difference)

        self._update_color()

        self.last.capture_post_update(self._vel, self._hit_sides)

        # reset
        self._vel_override.update(0, 0)
        self._force.update(0, 0)
        self._modified.update(0, 0)

        self._hit_sides.reset()

    def render(self) -> None:
        if self._redraw() or runtime.while_count <= 10:
            self.image = self.original
            self._prepare_redraw_image()

            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )
            if self._angle != 0:
                self.image = pygame.transform.rotate(
                    self.image, math.degrees(self._angle)
                )

        self.rect = self.image.get_rect()
        self.rect.center = display.scr_pos(self.pos)
