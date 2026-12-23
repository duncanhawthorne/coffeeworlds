from __future__ import annotations

from pygame import Vector2
from typing import Any

from game_state import display, input_state
from utils import collision_pixel_is_solid, objects_are_related


class World:
    def __init__(self) -> None:
        self.clones = []
        self.visual_map = None
        self.collision_map = None
        self.man = None
        self.cursor = None
        self.solids = []
        self.man_and_bots = []
        self.bots = []
        self.potential_opponents = []
        self.players = []
        self.list_of_deaths = []
        self.hearts = []

    def solid_at(self, real_pos: Vector2) -> Any | None:
        """Return the hit solid if the world position hits a solid pixel on any unrelated solid, else None."""
        by = input_state.hitter
        screen_pos = display.scr_pos(real_pos)
        x = int(screen_pos.x)
        y = int(screen_pos.y)
        for item in self.solids:
            # TODO: for speed, only run per-pixel checks on world.collision_map and use rect collision for players
            if objects_are_related(item, by, self) or not item.rect.collidepoint(x, y):
                continue

            # Convert screen offset within item.rect into source image pixel coordinates
            imagex = int((item.orig_size.x / item.width()) * (x - item.rect.left))
            imagey = int((item.orig_size.y / item.height()) * (y - item.rect.top))

            if collision_pixel_is_solid(item, imagex, imagey):
                return item
        return None


world = World()
