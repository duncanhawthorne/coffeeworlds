from __future__ import annotations

from dataclasses import dataclass


@dataclass
class HitSides:
    t: bool = False
    b: bool = False
    l: bool = False
    r: bool = False

    def reset(self) -> None:
        self.t = False
        self.b = False
        self.l = False
        self.r = False

    def copy_from(self, other: HitSides) -> None:
        self.t = other.t
        self.b = other.b
        self.l = other.l
        self.r = other.r

    def any(self) -> bool:
        return self.t or self.b or self.l or self.r

    def is_pinched(self) -> bool:
        return (self.t and self.b) or (self.l and self.r)

    def any_new_hit(self, last: HitSides) -> bool:
        return (
            (self.t and not last.t)
            or (self.b and not last.b)
            or (self.l and not last.l)
            or (self.r and not last.r)
        )
