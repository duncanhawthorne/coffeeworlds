from typing import Any

from .ground import Ground


class Heart(Ground):
    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        super().__init__(limage, limage2)
        self.full_state = 1
        self.time_since_last_health = 9000
        self.catch_count = 0
