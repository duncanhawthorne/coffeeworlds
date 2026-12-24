from __future__ import annotations

from typing import Any

import pygame
from pygame import Vector2

from utils import load_image


class Base(pygame.sprite.Sprite):
    """Lightweight base sprite with image, world position, scale, parent, and name."""

    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        self.parent: Any = self  # by default, so always a parent exists. ultimately means the parent of man is man
        super().__init__()  # call Sprite initializer
        self.original, self.rect = load_image(image_path, None)
        self.image = self.original.copy()

        if secondary_image_path is not None:
            self._secondary_original, _ = load_image(secondary_image_path, None)

        self.orig_size = Vector2(self.rect.width, self.rect.height)
        self.scale: float = self.rect.width
        self.pos = Vector2(0, 0)
        self.name: str | None = None

    def width(self) -> int | float:
        return self.scale

    def height(self) -> float:
        return self.scale / self.orig_size.x * self.orig_size.y
