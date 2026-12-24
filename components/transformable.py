from __future__ import annotations

import math

import pygame
from pygame.locals import BLEND_RGB_SUB

from display import display
from runtime import runtime

from .base import Base
from .render_cache import RenderCache
from .rgb_color import RGBColor


class Transformable(Base):
    """Base sprite with rotation, color-tinting, and cached scale/angle/color redraws."""

    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._angle: float = 0
        self._color = RGBColor(0, 0, 0)
        self._render_cache = RenderCache()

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

    def _prepare_redraw_image(self) -> None:
        pass

    def render(self) -> None:
        if self._redraw() or runtime.elapsed_time <= 10 / 60:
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
