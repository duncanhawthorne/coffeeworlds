from __future__ import annotations

from dataclasses import dataclass, field

import pygame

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
