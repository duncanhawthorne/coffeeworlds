from __future__ import annotations

import math
import random
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pygame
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


def _to_vector2(point: Any) -> pygame.Vector2:
    if isinstance(point, pygame.Vector2):
        return point
    if hasattr(point, "pos"):
        return point.pos
    return pygame.Vector2(point[0], point[1])


def distance(point_a: Any, point_b: Any) -> float:
    return _to_vector2(point_a).distance_to(_to_vector2(point_b))


# distance_2(p1[0], p1[1], p2[0], p2[1])


def distance_between_points(x1: float, y1: float, x2: float, y2: float) -> float:
    return pygame.Vector2(x1, y1).distance_to((x2, y2))


def find_angle(
    from_x: float, from_y: float, to_x: float, to_y: float
) -> float:  # angle a to b
    return math.pi + math.atan2((from_x - to_x), (from_y - to_y))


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
            input_state.mpx - input_state.gun_for_motion_tracking.xrectfixed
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
        tmpdist = (input_state.mpy - input_state.gun_for_motion_tracking.yrectfixed) / 4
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
        tmpdist = (input_state.mpx - input_state.gun_for_motion_tracking.xrectfixed) / 4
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
        tmpdist = (input_state.mpy - input_state.gun_for_motion_tracking.yrectfixed) / 4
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


def scr_pos(value0: float, value1: float) -> tuple[float, float]:
    return scr_pos_2(value0, "x"), scr_pos_2(value1, "y")


def real_pos(value0: float, value1: float) -> tuple[float, float]:
    return _real_pos_2(value0, "x"), _real_pos_2(value1, "y")


def find_empty_position(front: Any) -> tuple[int, int]:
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
                if is_black(*scr_pos(x + i, y + j)):
                    foundstart = False
                    break
    return x, y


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
        if world.front.scale != world.front.scalelast or 1 == 1:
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


def collide_point(self: Any) -> tuple[float, float] | None:
    if self.hashitlastt == 1:
        self.lasttest = "t"
        return self.x, self.y - self.scale / 2
    if self.hashitlastb == 1:
        self.lasttest = "b"
        return self.x, self.y + self.scale / 2
    if self.hashitlastl == 1:
        self.lasttest = "l"
        return self.x - self.height() / 2, self.y
    if self.hashitlastr == 1:
        self.lasttest = "r"
        return self.x + self.height() / 2, self.y

    if self.lasttest == "t":
        return self.x, self.y - self.scale / 2
    if self.lasttest == "b":
        return self.x, self.y + self.scale / 2
    if self.lasttest == "l":
        return self.x - self.height() / 2, self.y
    if self.lasttest == "r":
        return self.x + self.height() / 2, self.y


# anticlockwise = 1
def find_next(self: Any) -> tuple[float, ...]:
    found = False
    tmpangle = math.pi + find_angle(self.x, self.y, *collide_point(self))
    count = 1
    circlefrac = 1 / 32
    a, b = self.x, self.y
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
        if is_black(*scr_pos(a, b)):
            found = True
        count += circlefrac / 8

    if self.anticlockwise == 1:
        if self.lasttest == "t" and self.hashitlastr == 0:
            return a + 1 * self.scale, b
        if self.lasttest == "b" and self.hashitlastl == 0:
            return a - 1 * self.scale, b
        if self.lasttest == "l" and self.hashitlastt == 0:
            return a, b - 1 * self.scale
        if self.lasttest == "r" and self.hashitlastb == 0:
            return a, b + 1 * self.scale  # fixme origwidth
    else:
        if self.lasttest == "t" and self.hashitlastl == 0:
            return a - 1 * self.scale, b
        if self.lasttest == "b" and self.hashitlastr == 0:
            return a + 1 * self.scale, b
        if self.lasttest == "l" and self.hashitlastb == 0:
            return a, b + 1 * self.scale
        if self.lasttest == "r" and self.hashitlastt == 0:
            return a, b - 1 * self.scale  # fixme origwidth

    if self.anticlockwise == 1:
        if self.lasttest == "t" and self.hashitlastr == 1:
            return a, b + 1 * self.scale
        if self.lasttest == "b" and self.hashitlastl == 1:
            return a, b - 1 * self.scale
        if self.lasttest == "l" and self.hashitlastt == 1:
            return a + 1 * self.scale, b
        if self.lasttest == "r" and self.hashitlastb == 1:
            return (a - 1 * self.scale,)
    else:
        if self.lasttest == "t" and self.hashitlastl == 1:
            return a, b + 1 * self.scale
        if self.lasttest == "b" and self.hashitlastr == 1:
            return a, b - 1 * self.scale
        if self.lasttest == "l" and self.hashitlastb == 1:
            return a + 1 * self.scale, b
        if self.lasttest == "r" and self.hashitlastt == 1:
            return a - 1 * self.scale, b

    return a, b


def choose_clock(self: Any) -> None:
    plus = getattr(self, "anticlockwise", 0)
    if self.hashitlastt == 1:
        if self.xv >= 0:
            plus = 1
        else:
            plus = 0
    if self.hashitlastb == 1:
        if self.xv >= 0:
            plus = 0
        else:
            plus = 1
    if self.hashitlastl == 1:
        if self.yv >= 0:
            plus = 0
        else:
            plus = 1
    if self.hashitlastr == 1:
        if self.yv >= 0:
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


def is_black(x: float, y: float) -> bool:
    try:
        if (
            input_state.hitter.title == "bullet"
            and input_state.hitter.parent in world.home
        ):  # local players bullets
            firing = 1
        else:
            firing = 0
    except AttributeError:
        firing = 0

    by = input_state.hitter

    x = int(x)
    y = int(y)
    rx, ry = real_pos(x, y)  # needs top left to be at 0,0 to work
    for item in world.grounds:
        if not _objects_are_related(item, by):
            # fixme, for speed, should only do perpixel test on back in grounds, for everything else, just do rectcollide test
            if item.rect.collidepoint(
                x, y
            ):  # makes sure that the later pixel test is really on the image
                imagex, imagey = (
                    int(
                        (item.origwidth / item.width())
                        * (rx - _real_pos_2(item.rect.left, "x"))
                    ),
                    int(
                        (item.origheight / item.height())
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
                    (item.origwidth / item.width())
                    * (x - _real_pos_2(item.rect.left, "x"))
                ),
                int(
                    (item.origheight / item.height())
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
                            distance_between_points(imagex, imagey, i, j)
                            <= 7 * self.parent.scale / 30
                        ):
                            if collision_pixel_is_solid(item, i, j):
                                clear_collision_pixel(item, i, j)
                                for k in range(
                                    int(-(item.front.width() / item.origwidth) / 2),
                                    int((item.front.width() / item.origwidth) / 2),
                                ):
                                    for l in range(
                                        int(
                                            -(item.front.height() / item.origheight / 2)
                                        ),
                                        int(item.front.height() / item.origheight / 2),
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
                                                        / item.origwidth
                                                        + k
                                                    )
                                                    z = (
                                                        j
                                                        * item.front.height()
                                                        / item.origheight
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
