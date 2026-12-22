from typing import Any

from .base import Base


class Bullet(Base):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.explode: Any = None
        self.explodecount = 1
        self.explosive = False
