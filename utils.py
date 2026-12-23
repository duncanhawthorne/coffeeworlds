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
        return item.array[x][y] != 16777215

    w, h, solid = item.array
    if x < 0 or y < 0 or x >= w or y >= h:
        raise IndexError
    return solid[y * w + x] != 0


def clear_collision_pixel(item: Any, x: int, y: int) -> None:
    if wasm:
        w, h, solid = item.array
        if 0 <= x < w and 0 <= y < h:
            solid[y * w + x] = 0
    else:
        item.array[x][y] = 16777215


def is_black(real_pos: Vector2) -> bool:
    from components.bullet import Bullet

    try:
        if (
            isinstance(input_state.hitter, Bullet)
            and input_state.hitter.parent in world.man_and_bots
        ):  # local players bullets
            firing = 1
        else:
            firing = 0
    except AttributeError:
        firing = 0

    by = input_state.hitter

    screen_pos = display.scr_pos(real_pos)
    x = int(screen_pos.x)
    y = int(screen_pos.y)
    rx, ry = display.real_pos(Vector2(x, y))  # needs top left to be at 0,0 to work
    for item in world.solids:
        if not _objects_are_related(item, by):
            # fixme, for speed, should only do perpixel test on back in grounds, for everything else, just do rectcollide test
            if item.rect.collidepoint(
                x, y
            ):  # makes sure that the later pixel test is really on the image
                imagex, imagey = (
                    int(
                        (item.orig_size.x / item.width())
                        * (rx - display.real_pos_2(item.rect.left, "x"))
                    ),
                    int(
                        (item.orig_size.y / item.height())
                        * (ry - display.real_pos_2(item.rect.top, "y"))
                    ),
                )  # gets coords on image, relative to image

                try:  # i cant work out why, but sometimes the rect.collide_point test doesnt give me what i expect so i still put this inside a try test
                    # if not item.image.get_at((imagex , imagey)) == (255, 255, 255, 255): #the test to use if no array but just want to test image
                    # if item.array[int(imagex)][int(imagey)] != 0:
                    if collision_pixel_is_solid(
                        item, int(imagex), int(imagey)
                    ):  # isnt white
                        # if not item.array[int(imagex)][int(imagey)] == [255, 255, 255]:
                        if firing == 1:
                            if (
                                item in world.potential_opponents
                                or item is world.man
                                or item in world.bots
                            ):  # stuff abut the shooting switch
                                if (
                                    not [item, input_state.hitter.parent]
                                    in world.list_of_deaths
                                ):  # only add new deaths.
                                    world.list_of_deaths.append(
                                        [item, input_state.hitter.parent]
                                    )  # not really appropriate place in a test for an action to take place#needs parent as it is a bullet
                        input_state.is_black_object = item
                        return True  # first true deserves a return
                except (IndexError, AttributeError, TypeError):
                    return False
    return False  # if youve got through it all without a return
