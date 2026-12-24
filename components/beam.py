import math

import pygame
from pygame import Vector2

from display import display
from utils import distance, find_angle
from world import world

from .base import Base
from .transformable import Transformable


class Beam(Transformable):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._duration = 8 / 60  # seconds (equivalent to 8 frames at 60 FPS)
        self._elapsed = self._duration + 1.0
        self._firing_state = False
        self._on = False
        self._end = Vector2(0, 0)

    @staticmethod
    def raycast(
        start: Vector2,
        angle: float,
        steps: int,
        step_size: float = 5,
        ignore: Base | None = None,
    ) -> tuple[Base | None, Vector2 | None, Vector2 | None, int | None]:
        dx = math.sin(angle) * step_size
        dy = math.cos(angle) * step_size
        point = Vector2()
        last_clear = Vector2()
        has_point = False
        has_last_clear = False
        reached_i: int | None = None
        for i in range(steps):
            point.update(start.x + dx * i, start.y + dy * i)
            has_point = True
            reached_i = i
            hit_object = world.solid_at(point, ignore=ignore)
            if hit_object is not None:
                return (
                    hit_object,
                    point.copy(),
                    last_clear.copy() if has_last_clear else None,
                    reached_i,
                )
            last_clear.update(point)
            has_last_clear = True
        return (
            None,
            point.copy() if has_point else None,
            last_clear.copy() if has_last_clear else None,
            reached_i,
        )

    def _update_beam_geometry(self, start: Vector2, target: Vector2) -> None:
        self._firing_state = True
        progress = min(1.0, self._elapsed / self._duration) if self._duration > 0 else 1.0
        self._end = start + progress * (target - start)
        self.pos.update((self._end + start) / 2)
        self.scale = distance(self._end, start)
        self._angle = find_angle(start, self._end)

    def _check_beam_kill(self) -> None:
        if self.parent not in world.man_and_bots:
            return
        hit_target = world.solid_at(self._end, ignore=self.parent)
        if (
            hit_target in world.bots or hit_target in world.potential_opponents
        ) and [hit_target, self.parent] not in world.list_of_deaths:
            world.list_of_deaths.append([hit_target, self.parent])

    def _beam_width(self) -> int:
        return int(self.parent.scale / 6)

    def _render_beam(self, width: int) -> None:
        self.image = self.original
        try:
            self.image = pygame.transform.scale(
                self.image, (width, int(math.fabs(self.scale)))
            )
        except (pygame.error, ValueError, OverflowError):
            self.image = pygame.transform.scale(
                self.image, (50, int(math.fabs(self.scale)))
            )  # pygame crash if you scale too big
        self.image.fill(self.parent._color, None)
        self.image = pygame.transform.rotate(self.image, math.degrees(self._angle))

    def _reset_beam(self) -> None:
        self._firing_state = False
        self.pos.update(self.parent.pos)  # ie inside the parent

    def _render_hidden(self) -> None:
        self.image = pygame.transform.scale(self.original, (0, 0))  # ie disappear
        self.invalidate_render_cache()
        self.rect = self.image.get_rect()
        self.rect.center = display.scr_pos(self.pos)

    def render(self) -> None:
        if not self._firing_state:
            self._render_hidden()
            return
        if self._redraw():
            self._render_beam(self._beam_width())

        self.rect = self.image.get_rect()
        self.rect.center = display.scr_pos(self.pos)
