from __future__ import annotations

from dataclasses import dataclass, field

from pygame import Vector2

from .hit_sides import HitSides


@dataclass
class PreviousState:
    vel: Vector2 = field(default_factory=lambda: Vector2(0.0, 0.0))
    hit_sides: HitSides = field(default_factory=HitSides)
    scale: float = 0.0

    def capture_post_update(self, vel: Vector2, hit_sides: HitSides) -> None:
        self.vel.update(vel)
        self.hit_sides.copy_from(hit_sides)
