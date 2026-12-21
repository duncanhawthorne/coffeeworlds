from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass
from typing import Any, NamedTuple

import pygame
from pygame import Vector2
from pygame.locals import BLEND_RGB_SUB

import utils
from game_state import input_state, runtime, wasm, world
from sound import Sound, get_sound_array, hitwall
from utils import distance, is_black, load_image, make_alpha_surface, scr_pos


class RGBColor(NamedTuple):
    r: float = 0
    g: float = 0
    b: float = 0


@dataclass
class HitSides:
    t: int = 0
    b: int = 0
    l: int = 0
    r: int = 0

    def reset(self) -> None:
        self.t = 0
        self.b = 0
        self.l = 0
        self.r = 0

    def copy_from(self, other: HitSides) -> None:
        self.t = other.t
        self.b = other.b
        self.l = other.l
        self.r = other.r


class Base(pygame.sprite.Sprite):
    """Base class defining all the objects"""

    def get_global_names(self) -> list[str]:
        result = []
        for module_name in ("__main__", "client", __name__):
            module = sys.modules.get(module_name)
            if module is not None:
                for item, value in vars(module).items():
                    if value is self and item not in result:
                        result.append(item)
        return result

    def width(self) -> int | float:
        return self.scale

    def height(self) -> float:
        return self.scale / self.origwidth * self.origheight

    def redraw(self) -> bool:
        if self.rescale() or self.recolor() or self.reangle():
            result = True
        else:
            result = False
        return result

    def reangle(self) -> bool:
        result = self.angle != self.anglel
        self.anglel = self.angle
        return result

    def recolor(self) -> bool:
        result = (
            self.parent.color != self.colorl
            or self.parent.color != self.parent.colorl
        )
        self.colorl = self.parent.color
        return result

    def rescale(self) -> bool:
        result = self.scale != self.scalel
        self.scalel = self.scale
        return result

    def __init__(self, limage: Any = 0, limage2: Any = None) -> None:
        self.parent = self  # by default, so always a parent exists. ultimately means the parent of man is man
        super().__init__()  # call Sprite initializer
        self.image1, self.rect1 = load_image(limage, None)
        self.image, self.rect = self.image1, self.rect1
        # self.image_subpixel = SubPixelSurface(self.image)

        self.original1, self.rect1 = load_image(limage, None)
        self.original, self.rect = self.original1, self.rect1
        if limage2 is not None:
            self.image2, self.rect2 = load_image(limage2, None)  # for hearts
            self.original2, self.rect2 = load_image(limage2, None)  # for hearts

        self.image3, self.rect3 = make_alpha_surface(self.image1, 100)
        self.original3, self.rect3 = make_alpha_surface(self.image1, 100)

        self.origwidth = self.rect.width
        self.origheight = self.rect.height
        self.scale = self.rect.width
        self.scalel = None
        self.scalelast = 0  # so that it will do the first scale

        self.pos = Vector2(0, 0)
        self.vc = Vector2(0.0, 0.0)
        self.v = Vector2(0.0, 0.0)  # velocity supplied
        self.force = Vector2(0.0, 0.0)

        self.angle = 0
        self.anglel = None
        self.scaleincrement = 0.0

        self.t = 0.2  # time step
        self.mu = 0.1
        self.modified = Vector2(0, 0)
        self.jumpcount = 0

        self.hashit = 1
        self.hashit_sides = HitSides()

        self.last_vel = Vector2(0.0, 0.0)
        self.last_force = Vector2(0.0, 0.0)

        self.name = 0
        self.framecount = 100
        self.weregoing = 0
        self.pressingbutton3 = 0
        self.maxfrac = 10
        self.maxframe = 8

        self.fullstate = 1
        self.timesincelasthealth = 9000
        self.title = 0
        self.firingstate = 0
        self.timesinceupdate = 0
        self.explodecount = 1

        self.hashitlast = HitSides()
        self.catchcount = 0
        self.modifiedscale = 0
        self.lasthealth = 1
        self.lastscale = 0
        self.score = 0

        self.init = Vector2(0, 0)
        self.fixed = Vector2(0, 0)
        self.best = Vector2(0, 0)

        self.random = random.random()
        self.hookhitcount = 0

        self.color = RGBColor(0, 0, 0)
        self.colorl = RGBColor(0, 0, 0)

        self.explosive = 0
        self.hasflag = 0

        self.flagtaken = 0

        self.sound = Sound("sample.wav")
        if not wasm:
            try:
                self.sound.array = get_sound_array(self.sound.sound)
            except Exception:
                print(
                    "please install numeric for your version of python, a version for python 2.5 (windows) can be found on the pygame download page"
                )
        self.sound.parent = self

        # self.updated = 0
        self.flagbag = []

        self.tfirst = -1
        self.bfirst = -1
        self.lfirst = -1
        self.rfirst = -1
        self.lasttest = 0
        self.lasttest2 = 0
        self.listofblocks = []
        self.dealtwith = 0
        self.stopnow = 0
        self.werepoppin = 0
        self.oldlength = 0
        self.touching = 0

        self.targetfound = 0

        self.capturedlist = []
        self.captured = 0
        self.returned = 0

        try:
            self.target = world.man.init
        except AttributeError:
            self.target = Vector2()
        self.touchingcount = 0

        self.scroll = 0
        self.gunlist = []
        self.originallist = []
        self.state = 0
        self.lastscroll = 0
        self.on = 0
        self.onlast = 0
        self.blur = 0

    def update(self) -> None:  # man and otherss

        if self in world.home and not self in world.clones:
            for opponent in world.players:
                if opponent in world.grounds or opponent in world.bots:
                    if (
                        (opponent is not self) and opponent.name != self.name
                    ):  # so bot  cant pick up network image of self
                        if opponent.flag.flagtaken == 0:  # grab a flag
                            if (
                                distance(opponent.flag.pos, self.pos)
                                < self.scale / 1 + opponent.flag.height() / 2
                            ):
                                self.flagbag.append(opponent.flag)
                                self.capturedlist.append(opponent.name)

            if (
                distance(self.init, self.pos) < self.scale / 1 + self.flag.height() / 2
            ):  # bring it home
                if self.flag.x == self.init.x and self.flag.y == self.init.y:
                    self.captured = 1
                # if len(self.flagbag) != 0:
                # 	returnedflag.play(distance(self, focused))
            if distance(self.pos, self.flag.pos) < self.scale / 2:  # return your own flag
                if self.flag.x != self.init.x or self.flag.y != self.init.y:
                    if self.flag.flagtaken == 0:
                        self.returned = 1

        if self.title == "bullet":
            self.scale = self.parent.scale / 290 * 75
            self.scaledifference = 0
        self.scale *= world.master_scale

        self.lastscale = self.scale  # fixme, move to end of update?
        self.scale = self.scale * (100 + self.scaleincrement) / 100

        self.scaledifference = self.scale - self.lastscale

        # add forces together
        # variable forces already added in, so these must be adding not absolute!
        if self in world.home or self in world.clones:
            self.force.y += -self.vc.y * self.mu / 5  # /10   # friction, based on velocity
            if self.hashitlast.b == 0:
                self.force.x += -self.vc.x * self.mu
            else:
                self.force.x += (
                    -self.vc.x * self.mu
                )  # more friction if you are running on the bottom#possible

        # calculate new velocity based on acceleration
        self.vc += 2 * self.force * self.t

        # apply non physical absolute velocties
        if self.modified.x == 1:
            self.vc.x = self.v.x
        if self.modified.y == 1:
            self.vc.y = self.v.y

        self.maxfrac = (
            int(max(math.fabs(self.vc.x), math.fabs(self.vc.y)) / 20) + 1
        )  # plus 1 to stop zero division#the faster you go, the more it will stop you going through walls. (can still go through really thin walls though)
        # print self.maxfrac

        input_state.hitter = self
        if (
            self is world.man
            or (self.title == "bullet" and self.hashit == 0)
            or self in world.bots
            or self in world.clones
        ):  # correct line
            # if self is man:
            ########
            for frac in range(self.maxfrac + 1):
                # is these is_black test come back true, no action taken, ie dont move the man
                if (
                    is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x
                                + self.scale / 2
                                + self.vc.x * self.t * (frac / self.maxfrac),
                                self.pos.y,
                            )
                        )
                    )
                    or is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x
                                + self.scale / 2
                                + self.vc.x * self.t * (frac / self.maxfrac),
                                self.pos.y - self.height() / 4.0,
                            )
                        )
                    )
                    or is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x
                                + self.scale / 2
                                + self.vc.x * self.t * (frac / self.maxfrac),
                                self.pos.y + self.height() / 4.0,
                            )
                        )
                    )
                ):
                    self.hashit = 1
                    self.hashit_sides.r = 1
                    if self.vc.x >= 0:
                        self.vc.x *= frac / self.maxfrac
                    break
            if self.vc.x >= 0:  # so we dont end up moving twice
                self.pos.x += self.vc.x * self.t
            ########
            for frac in range(self.maxfrac + 1):
                if (
                    is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x
                                - self.scale / 2
                                + self.vc.x * self.t * (frac / self.maxfrac),
                                self.pos.y,
                            )
                        )
                    )
                    or is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x
                                - self.scale / 2
                                + self.vc.x * self.t * (frac / self.maxfrac),
                                self.pos.y - self.height() / 4.0,
                            )
                        )
                    )
                    or is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x
                                - self.scale / 2
                                + self.vc.x * self.t * (frac / self.maxfrac),
                                self.pos.y + self.height() / 4.0,
                            )
                        )
                    )
                ):
                    self.hashit = 1
                    self.hashit_sides.l = 1
                    if self.vc.x <= 0:
                        self.vc.x *= frac / self.maxfrac
                    break
            if self.vc.x <= 0:
                self.pos.x += self.vc.x * self.t
            ########
            for frac in range(self.maxfrac + 1):
                if (
                    is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x,
                                self.pos.y
                                + self.height() / 2
                                + self.vc.y * (frac / self.maxfrac) * self.t,
                            )
                        )
                    )
                    or is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x - self.scale / 4.0,
                                self.pos.y
                                + self.height() / 2
                                + self.vc.y * (frac / self.maxfrac) * self.t,
                            )
                        )
                    )
                    or is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x + self.scale / 4.0,
                                self.pos.y
                                + self.height() / 2
                                + self.vc.y * (frac / self.maxfrac) * self.t,
                            )
                        )
                    )
                ):
                    self.hashit = 1
                    self.hashit_sides.b = 1
                    self.jumpcount = 0  # say it has
                    if self.vc.y >= 0:
                        self.vc.y *= frac / self.maxfrac  # slow it down
                    break
            if self.vc.y >= 0:
                self.pos.y += self.vc.y * self.t
            #########
            for frac in range(self.maxfrac + 1):
                if (
                    is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x,
                                self.pos.y
                                - self.height() / 2
                                + self.vc.y * (frac / self.maxfrac) * self.t,
                            )
                        )
                    )
                    or is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x - self.scale / 4.0,
                                self.pos.y
                                - self.height() / 2
                                + self.vc.y * (frac / self.maxfrac) * self.t,
                            )
                        )
                    )
                    or is_black(
                        scr_pos(
                            Vector2(
                                self.pos.x + self.scale / 4.0,
                                self.pos.y
                                - self.height() / 2
                                + self.vc.y * (frac / self.maxfrac) * self.t,
                            )
                        )
                    )
                ):
                    self.hashit = 1
                    self.hashit_sides.t = 1
                    # if self is bot:
                    # 	print "touchin top"
                    if self.vc.y <= 0:
                        self.vc.y *= frac / self.maxfrac
            if self.vc.y <= 0:
                self.pos.y += self.vc.y * self.t

        else:
            self.pos += self.vc * self.t

        if self.title == "bullet":
            if (
                self.hashit == 1
            ):  # ie if it is a bullet, which has hit an object, ie ignore complicated bit above, and override
                if self.explodecount == 0:
                    self.explode.play(distance(self.pos, world.man.pos))
                    self.explodecount = 1

                    if self.explosive == 1:
                        # need to abstract into setblack, for many backgrounds
                        utils.destroy(self.pos.x, self.pos.y, self)

                self.pos.update(self.parent.pos)
                self.vc.update(0, 0)
            else:
                self.explodecount = 0

        # non phyiscal things
        if self.title == "bullet":  # ie if it is a bullet
            self.angle = math.pi + math.atan2(self.vc.x, self.vc.y)

        # this could be the thing blocking shooting when you are stuck between walls
        if self in world.home or self in world.clones:
            if (
                self.hashit_sides.b == 1 and self.hashit_sides.t == 1
            ):  # not perfect, it should check if expanding is going to make it collide, rather than whether t is colliding already
                if self.scaledifference > 0:
                    self.scale = self.lastscale
                    self.scaledifference = 0
            elif self.hashit_sides.l == 1 and self.hashit_sides.r == 1:
                if self.scaledifference > 0:
                    self.scale = self.lastscale
                    self.scaledifference = 0
            else:
                pass

        if self.scaledifference > 0:  # so when you shrink, just shrinks to the center
            if self.hashit_sides.b == 1:
                if is_black(
                    scr_pos(
                        Vector2(
                            self.pos.x,
                            self.pos.y
                            - (self.scale + self.scaledifference)
                            * self.height()
                            / self.width()
                            / 2,
                        )
                    )
                ):  # odd code#shouldnt this just have self.scale, as difference is already added
                    pass
                else:
                    self.pos.y -= (
                        self.scaledifference * self.height() / (self.width() * 2)
                    )
            if self.hashit_sides.t == 1:
                if is_black(
                    scr_pos(
                        Vector2(
                            self.pos.x,
                            self.pos.y
                            + (self.scale + self.scaledifference)
                            * self.height()
                            / self.width()
                            / 2,
                        )
                    )
                ):
                    pass
                else:
                    self.pos.y += (
                        self.scaledifference * self.height() / (self.width() * 2)
                    )
            if self.hashit_sides.l == 1:
                if is_black(
                    scr_pos(
                        Vector2(
                            self.pos.x + (self.scale + self.scaledifference), self.pos.y
                        )
                    )
                ):
                    pass
                else:
                    self.pos.x += self.scaledifference / 2
            if self.hashit_sides.r == 1:
                if is_black(
                    scr_pos(
                        Vector2(
                            self.pos.x - (self.scale + self.scaledifference), self.pos.y
                        )
                    )
                ):
                    pass
                else:
                    self.pos.x -= self.scaledifference / 2

        if self is world.man:  # opponents dont use this routine :(
            self.squishsoundcount = 0
            if self.hashit_sides.t == 1 and self.hashitlast.t == 0:
                self.squishsoundcount = 1
            if self.hashit_sides.b == 1 and self.hashitlast.b == 0:
                self.squishsoundcount = 1
            if self.hashit_sides.l == 1 and self.hashitlast.l == 0:
                self.squishsoundcount = 1
            if self.hashit_sides.r == 1 and self.hashitlast.r == 0:
                self.squishsoundcount = 1
            if self.squishsoundcount == 1:
                hitwall.play(0)

        try:
            self.updatecolor()
        except AttributeError:
            pass

        if self.redraw() or runtime.while_count <= 10:
            self.image = self.original

            if self in world.home and not self in world.clones:
                pygame.draw.circle(
                    self.image,
                    self.color,
                    (int(self.origwidth / 2), int(self.origheight / 2)),
                    int(self.origwidth * 0.4 + 1),
                    0,
                )  # could draw this circle onto a blank surface and then render that at subpixel places

            if self.title == "bullet":
                self.image = self.image.copy()
                self.image2 = self.original2.copy()
                self.image2.fill(
                    (
                        255 - self.parent.color.r,
                        255 - self.parent.color.g,
                        255 - self.parent.color.b,
                    ),
                    None,
                    BLEND_RGB_SUB,
                )
                self.image.blit(self.image2, (0, 0))

            self.image = pygame.transform.scale(
                self.image, (int(self.scale), int(self.height()))
            )
            if self.angle != 0:
                self.image = pygame.transform.rotate(
                    self.image, math.degrees(self.angle)
                )

        self.rect = self.image.get_rect()
        self.rect.center = scr_pos(self.pos)

        self.hashitlast.copy_from(self.hashit_sides)

        self.last_vel.update(self.vc)
        self.last_force.update(self.force)

        # reset
        self.v.update(0, 0)
        self.force.update(0, 0)
        self.modified.update(0, 0)

        self.hashit_sides.reset()
        self.scale /= world.master_scale
