from __future__ import annotations

import math
import random
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pygame
from pygame import Vector2
from pygame.locals import BLEND_RGBA_MULT, SRCALPHA

from game_state import display, input_state, wasm, world

DATA_DIR = Path(__file__).resolve().parent / "data"

_memory = {}


def last(
    arg: Any,
) -> (
    Any
):  # not used currently#my idea to replace test comparing current value of a variable to its value the last time it was checked
    # result = []
    found = 0
    for item in globals():
        if (
            globals()[item] is arg
        ):  # thank you python, for being awesome. now vaiables know their own names
            # print item
            if item in _memory:
                bob = _memory[item]
                _memory[item] = globals()[item]
                return bob  # ie return old value
            else:
                _memory[item] = globals()[item]
    if found == 0:
        return "wasnt in list"

    # if globals()[item] == memory[item]
    #    return True
    # else:
    #    return False
    # result.append(item)


# None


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


def scr_pos_2(value: float, coord: str) -> float:
    area = display.canvas.get_rect()
    if coord == "x":
        # this causes a problem i havent been able to work through due to circularity of ideas. means you can move the mouse and move the guy#done
        tmpdist = (
            input_state.mouse_pos.x - input_state.gun_for_motion_tracking.rect_fixed.x
        ) / 4  # so it moves with the mouse
        # tmpdist = (mpx - man.x)/4
        newpos = input_state.focused.fixed.x + tmpdist
        if (
            -(newpos - world.back.rect.width / 2) <= area.width / 2
        ):  # so it is block from going off the map
            centerx = world.back.rect.width / 2 - area.width / 2
        elif newpos - (-world.back.rect.width / 2) <= area.width / 2:
            centerx = (-world.back.rect.width / 2) + area.width / 2
        else:
            centerx = newpos
        returnvalue = (
            ((value - centerx) * world.master_scale + centerx) - centerx
        ) + area.width / 2
        return returnvalue
    else:
        tmpdist = (
            input_state.mouse_pos.y - input_state.gun_for_motion_tracking.rect_fixed.y
        ) / 4
        # tmpdist = (mpy - man.y)/4
        newpos = input_state.focused.fixed.y + tmpdist
        if -(newpos - world.back.rect.height / 2) <= area.height / 2:
            centery = world.back.rect.height / 2 - area.height / 2
        elif newpos - (-world.back.rect.height / 2) <= area.height / 2:
            centery = (-world.back.rect.height / 2) + area.height / 2
        else:
            centery = newpos
        return (
            ((value - centery) * world.master_scale + centery) - centery
        ) + area.height / 2


def _real_pos_2(value: float, coord: str) -> float:
    area = display.canvas.get_rect()
    if coord == "x":
        # tmpdist = 0
        tmpdist = (
            input_state.mouse_pos.x - input_state.gun_for_motion_tracking.rect_fixed.x
        ) / 4
        # tmpdist = (mpx - man.x)/4
        newpos = input_state.focused.fixed.x + tmpdist
        if -(newpos - world.back.rect.width / 2) <= area.width / 2:
            centerx = world.back.rect.width / 2 - area.width / 2
        elif newpos - (-world.back.rect.width / 2) <= area.width / 2:
            centerx = (-world.back.rect.width / 2) + area.width / 2
        else:
            centerx = newpos
        return (
            (
                (value - scr_pos_2(centerx, "x")) / world.master_scale
                + scr_pos_2(centerx, "x")
            )
            + centerx
        ) - area.width / 2
    else:
        # tmpdist = 0
        tmpdist = (
            input_state.mouse_pos.y - input_state.gun_for_motion_tracking.rect_fixed.y
        ) / 4
        # tmpdist = (mpy - man.y)/4
        newpos = input_state.focused.fixed.y + tmpdist
        if -(newpos - world.back.rect.height / 2) <= area.height / 2:
            centery = world.back.rect.height / 2 - area.height / 2
        elif newpos - (-world.back.rect.height / 2) <= area.height / 2:
            centery = (-world.back.rect.height / 2) + area.height / 2
        else:
            centery = newpos
        return (
            (
                (value - scr_pos_2(centery, "y")) / world.master_scale
                + scr_pos_2(centery, "y")
            )
            + centery
        ) - area.height / 2


def scr_pos(pos: Vector2) -> Vector2:
    return Vector2(scr_pos_2(pos.x, "x"), scr_pos_2(pos.y, "y"))


def real_pos(pos: Vector2) -> Vector2:
    return Vector2(_real_pos_2(pos.x, "x"), _real_pos_2(pos.y, "y"))


def find_empty_position(front: Any) -> Vector2:
    random.seed()
    count = 0
    foundstart = False
    input_state.hitter = 0
    x, y = 0, 0
    while not foundstart:
        count += 1
        x = random.randint(int(-front.scale / 2), int(front.scale / 2))
        y = random.randint(
            int(-front.height() / 2), int(front.scale / front.height() / 2)
        )
        foundstart = True
        for i in range(-18, 18):
            for j in range(-18, 18):
                if is_black(scr_pos(Vector2(x + i, y + j))):
                    foundstart = False
                    break
    return Vector2(x, y)


def debug_draw(a: float, b: float) -> None:
    pygame.draw.circle(
        world.front.image,
        (0, 0, 0),
        (int(a + world.front.scale / 2), int(b + world.front.height())),
        2,
        0,
    )


def make_alpha_surface(
    surf: Any, alpha: int
) -> tuple[pygame.Surface, pygame.Rect]:  # thanks claudio canepa
    global tmpsurf
    try:
        if world.front.scale != world.front.scale_last or 1 == 1:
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


def collide_point(self: Any) -> Vector2 | None:
    if self.last_hit_sides.t == 1:
        self.last_test = "t"
        return Vector2(self.pos.x, self.pos.y - self.scale / 2)
    if self.last_hit_sides.b == 1:
        self.last_test = "b"
        return Vector2(self.pos.x, self.pos.y + self.scale / 2)
    if self.last_hit_sides.l == 1:
        self.last_test = "l"
        return Vector2(self.pos.x - self.height() / 2, self.pos.y)
    if self.last_hit_sides.r == 1:
        self.last_test = "r"
        return Vector2(self.pos.x + self.height() / 2, self.pos.y)

    if self.last_test == "t":
        return Vector2(self.pos.x, self.pos.y - self.scale / 2)
    if self.last_test == "b":
        return Vector2(self.pos.x, self.pos.y + self.scale / 2)
    if self.last_test == "l":
        return Vector2(self.pos.x - self.height() / 2, self.pos.y)
    if self.last_test == "r":
        return Vector2(self.pos.x + self.height() / 2, self.pos.y)


# anticlockwise = 1
def find_next(self: Any) -> Vector2:
    found = False
    tmpangle = math.pi + find_angle(self.pos, collide_point(self))
    count = 1
    circlefrac = 1 / 32
    a, b = self.pos.x, self.pos.y
    while not found:
        if self.anticlockwise == 1:
            tmpangle += 2 * math.pi * circlefrac
        else:
            tmpangle -= 2 * math.pi * circlefrac
        a, b = (
            collide_point(self)[0] + count * self.scale * math.sin(tmpangle),
            collide_point(self)[1] + count * self.scale * math.cos(tmpangle),
        )  # fixme, needs origwidth trciks
        input_state.hitter = self
        if is_black(scr_pos(Vector2(a, b))):
            found = True
        count += circlefrac / 8

    if self.anticlockwise == 1:
        if self.last_test == "t" and self.last_hit_sides.r == 0:
            return Vector2(a + 1 * self.scale, b)
        if self.last_test == "b" and self.last_hit_sides.l == 0:
            return Vector2(a - 1 * self.scale, b)
        if self.last_test == "l" and self.last_hit_sides.t == 0:
            return Vector2(a, b - 1 * self.scale)
        if self.last_test == "r" and self.last_hit_sides.b == 0:
            return Vector2(a, b + 1 * self.scale)  # fixme origwidth
    else:
        if self.last_test == "t" and self.last_hit_sides.l == 0:
            return Vector2(a - 1 * self.scale, b)
        if self.last_test == "b" and self.last_hit_sides.r == 0:
            return Vector2(a + 1 * self.scale, b)
        if self.last_test == "l" and self.last_hit_sides.b == 0:
            return Vector2(a, b + 1 * self.scale)
        if self.last_test == "r" and self.last_hit_sides.t == 0:
            return Vector2(a, b - 1 * self.scale)  # fixme origwidth

    if self.anticlockwise == 1:
        if self.last_test == "t" and self.last_hit_sides.r == 1:
            return Vector2(a, b + 1 * self.scale)
        if self.last_test == "b" and self.last_hit_sides.l == 1:
            return Vector2(a, b - 1 * self.scale)
        if self.last_test == "l" and self.last_hit_sides.t == 1:
            return Vector2(a + 1 * self.scale, b)
        if self.last_test == "r" and self.last_hit_sides.b == 1:
            return Vector2(a - 1 * self.scale, b)
    else:
        if self.last_test == "t" and self.last_hit_sides.l == 1:
            return Vector2(a, b + 1 * self.scale)
        if self.last_test == "b" and self.last_hit_sides.r == 1:
            return Vector2(a, b - 1 * self.scale)
        if self.last_test == "l" and self.last_hit_sides.b == 1:
            return Vector2(a + 1 * self.scale, b)
        if self.last_test == "r" and self.last_hit_sides.t == 1:
            return Vector2(a - 1 * self.scale, b)

    return Vector2(a, b)


def choose_clock(self: Any) -> None:
    plus = getattr(self, "anticlockwise", 0)
    if self.last_hit_sides.t == 1:
        if self.v.x >= 0:
            plus = 1
        else:
            plus = 0
    if self.last_hit_sides.b == 1:
        if self.v.x >= 0:
            plus = 0
        else:
            plus = 1
    if self.last_hit_sides.l == 1:
        if self.v.y >= 0:
            plus = 0
        else:
            plus = 1
    if self.last_hit_sides.r == 1:
        if self.v.y >= 0:
            plus = 1
        else:
            plus = 0
    self.anticlockwise = plus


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


def is_black(pos: Vector2) -> bool:
    from components.bullet import Bullet

    try:
        if (
            isinstance(input_state.hitter, Bullet)
            and input_state.hitter.parent in world.home
        ):  # local players bullets
            firing = 1
        else:
            firing = 0
    except AttributeError:
        firing = 0

    by = input_state.hitter

    x = int(pos.x)
    y = int(pos.y)
    rx, ry = real_pos(Vector2(x, y))  # needs top left to be at 0,0 to work
    for item in world.grounds:
        if not _objects_are_related(item, by):
            # fixme, for speed, should only do perpixel test on back in grounds, for everything else, just do rectcollide test
            if item.rect.collidepoint(
                x, y
            ):  # makes sure that the later pixel test is really on the image
                imagex, imagey = (
                    int(
                        (item.orig_size.x / item.width())
                        * (rx - _real_pos_2(item.rect.left, "x"))
                    ),
                    int(
                        (item.orig_size.y / item.height())
                        * (ry - _real_pos_2(item.rect.top, "y"))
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
                                item in world.opponents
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


def destroy(x: float, y: float, self: Any) -> None:
    for item in world.grounds:
        if (
            item not in world.opponents
            and item is not world.man
            and item not in world.bots
        ):
            imagex, imagey = (
                int(
                    (item.orig_size.x / item.width())
                    * (x - _real_pos_2(item.rect.left, "x"))
                ),
                int(
                    (item.orig_size.y / item.height())
                    * (y - _real_pos_2(item.rect.top, "y"))
                ),
            )

            # valuesdone = []#this method you stop hashing lines#make it global if you want it to be perfect, but it is slow
            for i in range(
                int(imagex - 7 * self.parent.scale / 30),
                int(imagex + 7 * self.parent.scale / 30),
            ):
                for j in range(
                    int(imagey - 7 * self.parent.scale / 30),
                    int(imagey + 7 * self.parent.scale / 30),
                ):
                    try:
                        if (
                            distance(Vector2(imagex, imagey), Vector2(i, j))
                            <= 7 * self.parent.scale / 30
                        ):
                            if collision_pixel_is_solid(item, i, j):
                                clear_collision_pixel(item, i, j)
                                for k in range(
                                    int(-(item.front.width() / item.orig_size.x) / 2),
                                    int((item.front.width() / item.orig_size.x) / 2),
                                ):
                                    for l in range(
                                        int(
                                            -(
                                                item.front.height()
                                                / item.orig_size.y
                                                / 2
                                            )
                                        ),
                                        int(item.front.height() / item.orig_size.y / 2),
                                    ):
                                        for imageq in [
                                            item.front.image1,
                                            item.front.image3,
                                        ]:
                                            if imageq is None or (
                                                imageq == item.front.image3
                                                and not display.blurring
                                            ):  # image3 being the blur layer
                                                pass  # little hacky to speed up when not blurring
                                            else:
                                                imageq.lock()
                                                try:
                                                    y = (
                                                        i
                                                        * item.front.width()
                                                        / item.orig_size.x
                                                        + k
                                                    )
                                                    z = (
                                                        j
                                                        * item.front.height()
                                                        / item.orig_size.y
                                                        + l
                                                    )
                                                    r, g, b, a = imageq.get_at(
                                                        (int(y), int(z))
                                                    )
                                                    imageq.set_at(
                                                        (int(y), int(z)),
                                                        (r / 1.5, g / 1.5, b / 1.5),
                                                    )  # make darker is
                                                except IndexError:
                                                    pass
                                                imageq.unlock()
                    except (IndexError, AttributeError):
                        pass
