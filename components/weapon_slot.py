from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .gun import Gun


@dataclass
class WeaponSlot:
    gun: Gun
    projectiles: list[Any]
