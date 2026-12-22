import math
from typing import Any

import pygame
from pygame import Vector2

from game_state import input_state, world
from utils import distance, find_angle, is_black, scr_pos

from .base import Base


class Beam(Base):
    def __init__(
        self, image_path: Any = 0, secondary_image_path: Any = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self.frame_count = 100
        self.max_frame = 8
        self.were_going = False
        self.firing_state = False
        self.on = False
        self.on_last = False
        self.end = Vector2(0, 0)

    @staticmethod
    def raycast(
        start: Vector2, angle: float, steps: int, step_size: float = 5
    ) -> tuple[bool, Vector2 | None, Vector2 | None, int | None]:
        dx = math.sin(angle) * step_size
        dy = math.cos(angle) * step_size
        point: Vector2 | None = None
        last_clear: Vector2 | None = None
        reached_i: int | None = None
        for i in range(steps):
            point = Vector2(start.x + dx * i, start.y + dy * i)
            reached_i = i
            if is_black(scr_pos(point)):
                return True, point, last_clear, reached_i
            last_clear = point
        return False, point, last_clear, reached_i

    def _update_beam_geometry(self, start: Vector2, target: Vector2) -> None:
        self.firing_state = True
        self.end = start + (self.frame_count / self.max_frame) * (target - start)
        self.pos.update((self.end + start) / 2)
        self.scale = distance(self.end, start)
        self.angle = find_angle(start, self.end)

    def _check_beam_kill(self) -> None:
        input_state.hitter = self.parent
        is_black(
            scr_pos(self.end)
        )  # should be true#just here to get isblackobject output
        if (
            input_state.is_black_object in world.bots
            or input_state.is_black_object in world.opponents
        ):
            if [input_state.is_black_object, self.parent] not in world.list_of_deaths:
                world.list_of_deaths.append([input_state.is_black_object, self.parent])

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
        self.image.fill(self.parent.color, None)
        self.image = pygame.transform.rotate(self.image, math.degrees(self.angle))

    def _reset_beam(self) -> None:
        self.parent.hook_hit_count = 0
        self.firing_state = False
        self.pos.update(self.parent.pos)  # ie inside the parent

    def _render_hidden(self) -> None:
        self.image = pygame.transform.scale(self.original, (0, 0))  # ie disappear
        self.invalidate_render_cache()
        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos)

    def render(self) -> None:
        if not self.firing_state:
            self._render_hidden()
            return
        if self._redraw():
            self._render_beam(self._beam_width())

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos)
