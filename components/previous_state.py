from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from pygame import Vector2

from .hit_sides import HitSides

if TYPE_CHECKING:
    from .base import Base


@dataclass
class PreviousState:
    vel: Vector2 = field(default_factory=lambda: Vector2(0.0, 0.0))
    hit_sides: HitSides = field(default_factory=HitSides)
    scale: float = 0.0

    def capture_post_update(self, obj: Base) -> None:
        self.vel.update(obj.vel)
        self.hit_sides.copy_from(obj.hit_sides)
