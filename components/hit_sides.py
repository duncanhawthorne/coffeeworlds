from __future__ import annotations

from dataclasses import dataclass


@dataclass
class HitSides:
    t: int = 0
    b: int = 0
    l: int = 0
    r: int = 0

    def reset(self) -> None:
        self.t = 0
        self.b = 0
        self.l = 0
        self.r = 0

    def copy_from(self, other: HitSides) -> None:
        self.t = other.t
        self.b = other.b
        self.l = other.l
        self.r = other.r

    def any(self) -> bool:
        return bool(self.t or self.b or self.l or self.r)

    def is_pinched(self) -> bool:
        return (self.t == 1 and self.b == 1) or (self.l == 1 and self.r == 1)

    def any_new_hit(self, last: HitSides) -> bool:
        return (
            (self.t == 1 and last.t == 0)
            or (self.b == 1 and last.b == 0)
            or (self.l == 1 and last.l == 0)
            or (self.r == 1 and last.r == 0)
        )
