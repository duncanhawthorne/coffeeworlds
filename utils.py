from __future__ import annotations

import math
from collections.abc import Sequence
from enum import Enum, auto
from pathlib import Path
from typing import TYPE_CHECKING

import pygame
from pygame import Vector2

if TYPE_CHECKING:
    from components.base import Base
    from world import World

DATA_DIR = Path(__file__).resolve().parent / "data"


class Axis(Enum):
    X = auto()
    Y = auto()


def objects_are_related(first: Base, second: Base | None, world: World) -> bool:
    try:
        if first is second or first is second.parent or second is first.parent:
            return True
    except AttributeError:
        pass

    try:
        if first.name == second.name and first.name is not None:
            return True
    except AttributeError:
        pass

    try:
        if first.name is not None and second.parent.name == first.name:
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
    filename: str, colorkey: int | tuple[int, int, int] | None = None
) -> tuple[pygame.Surface, pygame.Rect]:
    from display import display

    fullname = DATA_DIR / filename
    image = pygame.image.load(fullname)
    if display.alpha_format is not None:
        image = image.convert(display.alpha_format)
    else:
        image = image.convert_alpha()
    return image, image.get_rect()


def load_sound(filename: str) -> pygame.mixer.Sound:
    fullname = DATA_DIR / filename
    sound = pygame.mixer.Sound(fullname)
    return sound
