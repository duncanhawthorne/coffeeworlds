from __future__ import annotations

import random
from typing import TYPE_CHECKING

import pygame
from pygame import Vector2

import config
from display import display
from runtime import wasm
from utils import (
    Axis,
    clear_collision_pixel,
    collision_pixel_is_solid,
    distance,
)
from world import world

from .transformable import Transformable

if TYPE_CHECKING:
    from .bullet import Bullet


class Ground(Transformable):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._image1 = self.image
        self._image3: pygame.Surface | None = None

    def find_empty_position(self) -> Vector2:
        random.seed()
        count = 0
        foundstart = False
        x, y = 0, 0
        while not foundstart:
            count += 1
            x = random.randint(int(-self.scale / 2), int(self.scale / 2))
            y = random.randint(
                int(-self.height() / 2), int(self.scale / self.height() / 2)
            )
            foundstart = True
            for i in range(-18, 18):
                for j in range(-18, 18):
                    if world.solid_at(Vector2(x + i, y + j)):
                        foundstart = False
                        break
        return Vector2(x, y)

    def destroy(self, x: float, y: float, bullet: Bullet) -> None:
        radius = 7 * bullet.parent.scale / 30
        for item in world.solids:
            if (
                item in world.potential_opponents
                or item is world.man
                or item in world.bots
            ):
                continue

            imagex = int(
                (item.orig_size.x / item.width())
                * (x - display.real_pos_2(item.rect.left, Axis.X))
            )
            imagey = int(
                (item.orig_size.y / item.height())
                * (y - display.real_pos_2(item.rect.top, Axis.Y))
            )
            scale_x = self.width() / item.orig_size.x
            scale_y = self.height() / item.orig_size.y
            k_range = range(int(-scale_x / 2), int(scale_x / 2))
            m_range = range(int(-scale_y / 2), int(scale_y / 2))
            images = [
                img
                for img in (self._image1, self._image3)
                if img is not None
                and not (
                    img == self._image3 and not display.blurring
                )  # image3 being the blur layer; little hacky to speed up when not blurring
            ]

            # valuesdone = []#this method you stop hashing lines#make it global if you want it to be perfect, but it is slow
            for i in range(int(imagex - radius), int(imagex + radius)):
                for j in range(int(imagey - radius), int(imagey + radius)):
                    try:
                        if distance(Vector2(imagex, imagey), Vector2(i, j)) > radius:
                            continue
                        if not collision_pixel_is_solid(item, i, j):
                            continue
                        clear_collision_pixel(item, i, j)
                        for k in k_range:
                            for m in m_range:
                                px = int(i * scale_x + k)
                                py = int(j * scale_y + m)
                                for imageq in images:
                                    imageq.lock()
                                    try:
                                        r, g, b, _a = imageq.get_at((px, py))
                                        imageq.set_at(
                                            (px, py), (r / 1.5, g / 1.5, b / 1.5)
                                        )  # make darker is
                                    except IndexError:
                                        pass
                                    imageq.unlock()
                    except (IndexError, AttributeError):
                        pass

    def update(self, dt: float = 0.0) -> None:
        # blurring stuff
        if (
            self is world.visual_map and not display.needs_mask
        ):  # more general needed for more fronts#general fixme on thihs point#ie if self in fronts
            if display.blur == display.BLUR_ACTIVE and self._image3 is not None:
                self._image3.set_alpha(display.blur_alpha())
                self.image = self._image3
            elif display.blur == display.BLUR_OFF:
                self.image = self._image1

    def render(self) -> None:
        if self is world.collision_map:
            return
        if (
            self._redraw()
        ):  # we dont want to have to redo scaling images for these big images everytime
            self._image1 = pygame.transform.scale(
                self.original, (int(self.scale), int(self.height()))
            )
            if display.blurring and (not wasm or config.SHOULD_BLUR_ON_WASM):
                self._image3 = self._image1.convert()
                self._image3.set_alpha(100)
            else:
                self._image3 = None
            self.image = (
                self._image1
            )  # just the first time setup#should be done elsewhere fixme

            self.rect = (
                self.image.get_rect()
            )  # can be tabbed, as this only changes if the image changes, ie needs a redraw (FIXME, ie put me everywhere)
        self.rect.center = display.scr_pos(self.pos)
