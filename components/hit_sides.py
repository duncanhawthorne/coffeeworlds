from __future__ import annotations

from dataclasses import dataclass


@dataclass
class HitSides:
    top: bool = False
    bottom: bool = False
    left: bool = False
    right: bool = False

    def reset(self) -> None:
        self.top = False
        self.bottom = False
        self.left = False
        self.right = False

    def copy_from(self, other: HitSides) -> None:
        self.top = other.top
        self.bottom = other.bottom
        self.left = other.left
        self.right = other.right

    def any(self) -> bool:
        return self.top or self.bottom or self.left or self.right

    def is_pinched(self) -> bool:
        return (self.top and self.bottom) or (self.left and self.right)

    def any_new_hit(self, last: HitSides) -> bool:
        return (
            (self.top and not last.top)
            or (self.bottom and not last.bottom)
            or (self.left and not last.left)
            or (self.right and not last.right)
        )
