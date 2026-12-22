from __future__ import annotations

import colorsys
from typing import NamedTuple


class RGBColor(NamedTuple):
    r: float = 0
    g: float = 0
    b: float = 0

    def invert(self) -> RGBColor:
        return RGBColor(255 - self.r, 255 - self.g, 255 - self.b)

    @classmethod
    def from_hsv(cls, h: float, s: float, v: float) -> RGBColor:
        r, g, b = colorsys.hsv_to_rgb(h, s, v)
        return cls(r * 255, g * 255, b * 255)
