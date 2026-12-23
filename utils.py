from __future__ import annotations

import math
import pygame
from collections.abc import Sequence
from pathlib import Path
from pygame import Vector2
from pygame.locals import BLEND_RGBA_MULT, SRCALPHA
from typing import Any

from game_state import display, input_state, wasm, world

DATA_DIR = Path(__file__).resolve().parent / "data"


def _objects_are_related(first: Any, second: Any) -> bool:
    try:
        if first is second or first is second.parent or second is first.parent:
            return True
    except AttributeError:
        pass

    try:
        if first.name == second.name and first.name != 0:
            return True
    except AttributeError:
        pass

    try:
        if second.parent.name == first.name:
            return True
    except AttributeError:
        pass

    return second in world.bots and first in world.players


def distance(
    point_a: Vector2,
    point_b: Vector2,
) -> float:
    return point_a.distance_to(point_b)


def find_angle(
    from_pos: Vector2,
    to_pos: Vector2,
) -> float:  # angle a to b
    delta = from_pos - to_pos
    return math.pi + math.atan2(delta.x, delta.y)


def score_rank(score: float, scores: Sequence[float]) -> int:
    rank = -1  # as it is going to match itself
    for i in range(len(scores)):
        if score <= scores[i]:  # note < on its own gives tradition positions
            rank += 1
    return rank


def load_image(
    filename: str, colorkey: Any = None
) -> tuple[pygame.Surface, pygame.Rect]:
    fullname = DATA_DIR / filename
    image = pygame.image.load(fullname)
    image = image.convert_alpha()
    return image, image.get_rect()


def load_sound(filename: str) -> pygame.mixer.Sound:
    fullname = DATA_DIR / filename
    sound = pygame.mixer.Sound(fullname)
    return sound


def make_alpha_surface(
    surf: Any, alpha: int
) -> tuple[pygame.Surface, pygame.Rect]:  # thanks claudio canepa
    global tmpsurf
    try:
        if world.visual_map.scale != world.visual_map.last.scale or 1 == 1:
            tmpsurf = pygame.transform.scale(
                tmpsurf, (int(surf.scale), int(surf.height()))
            )
        print("sucessful try")
    # if tmpsurf.hopingforacrash == 1:
    #    None
    except (AttributeError, NameError):
        tmpsurf = pygame.Surface(surf.get_size(), SRCALPHA, 32)
    tmpsurf.fill((255, 255, 255, alpha))
    # tmpsurf.blit( surf, (0,0), None, BLEND_RGB_SUB)
    # BLEND_RGB_SUB
    tmpsurf.blit(surf, (0, 0), None, BLEND_RGBA_MULT)
    return tmpsurf, tmpsurf.get_rect()


def make_collision_array(surface: pygame.Surface) -> Any:
    if not wasm:
        return pygame.surfarray.array2d(surface)
    w, h = surface.get_size()
    raw = pygame.image.tobytes(surface, "RGB")
    solid = bytearray(
        1 if (r != 255 or g != 255 or b != 255) else 0
        for r, g, b in zip(raw[0::3], raw[1::3], raw[2::3])
    )
    return (w, h, solid)


def collision_pixel_is_solid(item: Any, x: int, y: int) -> bool:
    if not wasm:
        w, h = item.array.shape
        if x < 0 or y < 0 or x >= w or y >= h:
            return False
        return item.array[x][y] != 16777215

    w, h, solid = item.array
    if x < 0 or y < 0 or x >= w or y >= h:
        return False
    return solid[y * w + x] != 0


def clear_collision_pixel(item: Any, x: int, y: int) -> None:
    if wasm:
        w, h, solid = item.array
        if 0 <= x < w and 0 <= y < h:
            solid[y * w + x] = 0
    else:
        item.array[x][y] = 16777215


def solid_at(real_pos: Vector2) -> Any | None:
    """Return the hit solid if the world position hits a solid pixel on any unrelated solid, else None."""
    by = input_state.hitter
    screen_pos = display.scr_pos(real_pos)
    x = int(screen_pos.x)
    y = int(screen_pos.y)
    for item in world.solids:
        # TODO: for speed, only run per-pixel checks on world.collision_map and use rect collision for players
        if _objects_are_related(item, by) or not item.rect.collidepoint(x, y):
            continue

        # Convert screen offset within item.rect into source image pixel coordinates
        imagex = int((item.orig_size.x / item.width()) * (x - item.rect.left))
        imagey = int((item.orig_size.y / item.height()) * (y - item.rect.top))

        if collision_pixel_is_solid(item, imagex, imagey):
            return item
    return None
