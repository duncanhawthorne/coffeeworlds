from __future__ import division, absolute_import, print_function

import math

import pygame
import pygame
import six
from pygame.locals import (
    KEYDOWN,
    KEYUP,
    K_a,
    K_d,
    K_ESCAPE,
    K_f,
    K_q,
    K_r,
    K_s,
    K_SPACE,
    K_w,
    MOUSEBUTTONDOWN,
    MOUSEBUTTONUP,
    QUIT,
)
from six.moves import input
from six.moves import range

import data
import game_state
from Net import receive_data, send_data
from sound import changegun, clone, explode, fire, gotlife, hookfire, jump, pistolfire
from utils import distance, find_angle, is_black, real_pos, scr_pos


class _LocalState:
    def __init__(self):
        self.pressinga = 0
        self.pressingd = 0
        self.pressingbutton3 = 0
        self.tmpcount = 0


_local_state = _LocalState()


def handle_input(events):
    man = game_state.focused
    game_state.hitter = man
    game_state.mpx, game_state.mpy = pygame.mouse.get_pos()
    if man.scale < 5:  # provides minimum scaling
        man.scaleincrement = 0
    for event in events:
        if event.type == pygame.VIDEORESIZE:
            game_state.small_resolution = event.size
            game_state.screen = pygame.display.set_mode(
                game_state.small_resolution, pygame.RESIZABLE
            )  # event.size gives the size of the resized window as a rect
        if (
            event.type == QUIT
            or (event.type == KEYDOWN and event.key == K_q)
            or (event.type == KEYDOWN and event.key == K_ESCAPE)
        ):
            game_state.going_down_for_quit = 1
            return
        if event.type == KEYDOWN:
            if event.key == K_f:
                if game_state.fullscreen == 0:
                    game_state.fullscreen = 1
                    pygame.event.set_grab(1)
                    game_state.screen = pygame.display.set_mode(
                        game_state.resolution, pygame.FULLSCREEN
                    )
                else:
                    game_state.fullscreen = 0
                    pygame.event.set_grab(0)
                    game_state.screen = pygame.display.set_mode(
                        game_state.small_resolution, pygame.RESIZABLE
                    )
            if event.key == K_r:  # reset key
                for flag in man.flagbag:
                    # print "flag dropped"
                    man.flagbag.remove(flag)
                    if data.client_server_sock is not None:
                        send_data(
                            data.client_server_sock,
                            ["update", "FR", {"name": flag.parent.name}],
                        )
                        receive_data(data.client_server_sock)
                gotlife.play(0)
                man.x = man.init.x
                man.y = man.init.y
                man.xv = 0
                man.modifiedx = 1
                man.modifiedy = 1
                man.b.modifiedx = 1
                man.b.modifiedy = 1

                for itemtmp in man.gunlist[0][1]:
                    itemtmp.hashit = 1

                man.gun1.b.hashit = 1

                man.yv = 0
                man.scale = 30
                man.hashitr = 0
                man.hashitl = 0
                man.hashitb = 0
                man.hashitt = 0
                _local_state.pressingbutton3 = 0
                man.hook.pressingbutton3 = 0
                man.jumpcount = 0

                if game_state.blurring:
                    game_state.blur = 1
            if event.key == K_w:
                man.scaleincrement = +5
                man.modifiedscale = 1
            elif event.key == K_s:
                if man.scale > 5:
                    man.scaleincrement = -5
                man.modifiedscale = 1
            elif event.key == K_a:
                _local_state.pressinga = 1
            elif event.key == K_d:
                _local_state.pressingd = 1
            elif event.key == K_SPACE:
                if man.jumpcount == 0 or man.jumpcount == 1:
                    jump.play(0)
                    man.modifiedy = 1
                    if man.yvc >= 0:  # ie going down#to allow double jumping
                        man.yv = -220 * (man.scale / 100) * game_state.master_scale

                    else:
                        man.yv += -220 * (man.scale / 100) * game_state.master_scale

                    man.jumpcount += 1
        elif event.type == MOUSEBUTTONDOWN:
            if event.button == 4:
                if man is game_state.man:
                    changegun.play(0)
                    man.scroll += 1
                    man.gun = man.gunlist[man.scroll % len(man.gunlist)][0]
                    man.b = man.gunlist[man.scroll % len(man.gunlist)][1][0]
                    game_state.d_sprite_list[
                        game_state.d_sprite_list.index(
                            man.gunlist[(man.scroll - 1) % len(man.gunlist)][0]
                        )
                    ] = man.gunlist[man.scroll % len(man.gunlist)][0]
            if event.button == 5:
                if man is game_state.man:
                    changegun.play(0)
                    man.scroll -= 1
                    man.gun = man.gunlist[man.scroll % len(man.gunlist)][0]
                    man.b = man.gunlist[man.scroll % len(man.gunlist)][1][0]
                    game_state.d_sprite_list[
                        game_state.d_sprite_list.index(
                            man.gunlist[(man.scroll + 1) % len(man.gunlist)][0]
                        )
                    ] = man.gunlist[man.scroll % len(man.gunlist)][0]
            if event.button == 1:

                if (
                    game_state.focused == game_state.man.clone
                ):  # needs to above where it is set to be man.clone
                    game_state.cursor.parent = game_state.man
                    game_state.cursor.scalel = 0  # hack to make colors update
                    explode.play(0)
                    game_state.man.clone.scaleincrement = 0
                    game_state.man.clone.state = 0

                    game_state.man.clone.hook.weregoing = 0
                    game_state.man.clone.hook.pressingbutton3 = 0
                    for playertmp in game_state.opponents + game_state.home:
                        if (
                            distance(playertmp, game_state.man.clone) <= 80
                        ):  # so no advantage to scaling
                            if (
                                not [playertmp, game_state.man]
                                in game_state.list_of_deaths
                            ):  # only add new deaths.
                                game_state.list_of_deaths.append(
                                    [playertmp, game_state.man]
                                )
                    game_state.d_sprite_list.remove(game_state.man.clone)
                    game_state.d_sprite_list.remove(game_state.man.clone.hook)
                    game_state.focused = game_state.man
                    game_state.gun_for_motion_tracking.parent = game_state.focused

                if man is game_state.man:
                    if man.scroll % len(man.gunlist) == 0:
                        for itemtmp in man.gunlist[0][1]:
                            man.b = itemtmp
                            if man.b.hashit == 1:  # make sure in sync

                                man.b.explodecount = 0
                                man.b.explosive = 0
                                pistolfire.play(0)
                                man.b.hashit = 0
                                man.b.angle = man.gun.angle
                                man.b.x = int(man.x)
                                man.b.y = int(man.y)
                                man.b.xv = (
                                    int(
                                        500
                                        * -math.sin(man.gun.angle)
                                        * (man.scale / 100)
                                    )
                                    * game_state.master_scale
                                    + man.xvlast
                                )

                                man.b.yv = (
                                    int(
                                        500
                                        * -math.cos(man.gun.angle)
                                        * (man.scale / 100)
                                    )
                                    * game_state.master_scale
                                    + man.yvlast
                                )

                                man.b.modifiedx = 1
                                man.b.modifiedy = 1
                                break

                    if man.scroll % len(man.gunlist) == 1:
                        if man.b.hashit == 1:  # make sure in sync
                            man.b.explodecount = 0
                            man.b.explosive = 1
                            fire.play(0)
                            man.b.hashit = 0
                            man.b.angle = man.gun.angle
                            man.b.x = int(man.x)
                            man.b.y = int(man.y)
                            man.b.xv = (
                                int(200 * -math.sin(man.gun.angle) * (man.scale / 100))
                                * game_state.master_scale
                                + man.xvlast
                            )

                            man.b.yv = (
                                int(200 * -math.cos(man.gun.angle) * (man.scale / 100))
                                * game_state.master_scale
                                + man.yvlast
                            )

                            man.b.modifiedx = 1
                            man.b.modifiedy = 1
                    if man.scroll % len(man.gunlist) == 2:
                        man.gunlist[2][0].laser0.on = 1
                    if man.scroll % len(man.gunlist) == 3:
                        man.gunlist[3][0].flame.on = 1

                    if man.scroll % len(man.gunlist) == 4:
                        clone.play(0)
                        game_state.cursor.parent = game_state.man.clone
                        game_state.cursor.scalel = 0  # hack to make colors update
                        game_state.d_sprite_list.append(man.clone)
                        game_state.d_sprite_list.append(man.clone.hook)
                        man.clone.x, man.clone.y = man.x, man.y
                        man.clone.scale = man.scale
                        man.clone.xv = 0
                        man.clone.yv = 0
                        man.clone.modifiedx = 1
                        man.clone.modifiedy = 1
                        man.clone.state = 1
                        man.hook.weregoing = 0
                        man.hook.pressingbutton3 = 0
                        man.scaleincrement = 0
                        game_state.gun_for_motion_tracking.parent = man.clone
                        game_state.focused = man.clone
            if event.button == 3:
                _local_state.pressingbutton3 = 1
                man.hook.pressingbutton3 = 1
        elif event.type == KEYUP:
            if event.key == K_w:
                man.scaleincrement = 0
                man.modifiedscale = 0
            elif event.key == K_s:
                man.scaleincrement = 0
                man.modifiedscale = 0
            elif event.key == K_a:
                _local_state.pressinga = 0
            elif event.key == K_d:
                _local_state.pressingd = 0
        elif event.type == MOUSEBUTTONUP:
            if event.button == 3:
                _local_state.pressingbutton3 = 0
                man.hook.pressingbutton3 = 0

            if event.button == 1:
                if game_state.focused is game_state.man:
                    game_state.focused.gunlist[3][
                        0
                    ].flame.on = 0  # cant just check man, but man only gets updated at top of this routine
    if _local_state.pressingbutton3 == 1:
        if _local_state.tmpcount == 0:  # set it up, one time only, but on every click
            tmpangle = find_angle(
                man.x, man.y, *real_pos(game_state.mpx, game_state.mpy)
            )  # *to turn into tuple
            for itmp in range(0, int(70 * man.scale / 32 * game_state.master_scale)):

                hookfire.play(0)
                if is_black(
                    *scr_pos(
                        man.x + math.sin(tmpangle) * itmp * 5,
                        man.y + math.cos(tmpangle) * itmp * 5,
                    )
                ):
                    man.hook.weregoing = 1

                    man.cross.x, man.cross.y = (
                        man.x + math.sin(tmpangle) * itmp * 5,
                        man.y + math.cos(tmpangle) * itmp * 5,
                    )
                    man.cross.hookedobject = (
                        game_state.is_black_object
                    )  # this is useful is the object moves, so the hook can stay stuck to the relative part
                    man.cross.relativex = man.cross.x - game_state.is_black_object.x
                    man.cross.relativey = man.cross.y - game_state.is_black_object.y
                    man.cross.x, man.cross.y = (
                        man.cross.relativex + man.cross.hookedobject.x,
                        man.cross.relativey + man.cross.hookedobject.y,
                    )
                    break
                else:
                    man.hook.weregoing = 0
                    man.cross.x, man.cross.y = (
                        man.x + math.sin(tmpangle) * itmp * 5,
                        man.y + math.cos(tmpangle) * itmp * 5,
                    )

            _local_state.tmpcount = 1  # so we dont redo the setup
        if (
            man.hook.weregoing == 1 and man.hook.framecount == man.maxframe
        ):  # check this every click, every fraction of hold, but only act on good clikcs
            man.cross.x, man.cross.y = (
                man.cross.relativex + man.cross.hookedobject.x,
                man.cross.relativey + man.cross.hookedobject.y,
            )  # in case hookedobject has moved
            man.hook.distance = distance(man, man.cross)
            man.yf += (
                0.4
                * man.hook.distance
                * math.cos(man.hook.angle)
                * (man.scale / 100)
                * game_state.master_scale
            )  # not perfect, should be hookdistance-man.width. ie hook from closest side of man, not from center

            man.xf += (
                0.4
                * man.hook.distance
                * math.sin(man.hook.angle)
                * (man.scale / 100)
                * game_state.master_scale
            )

    else:  # ie stopped pressing button3
        hookfire.stop()
        _local_state.tmpcount = 0  # so allow to go back into the setup
        man.hook.framecount = 1
    if _local_state.pressinga == 1:
        if man.xvc >= 0:  # moving right
            man.xf += -200 * (man.scale / 100) * game_state.master_scale

        else:  # moving left
            if man.xvc >= -10.0 * (man.scale / 100) * game_state.master_scale:

                man.xf += -200 * (man.scale / 100) * game_state.master_scale

            else:  # maximum speed
                man.xf += -20 * (man.scale / 100) * game_state.master_scale

    if _local_state.pressingd == 1:
        if man.xvc <= 0:  # moving left
            man.xf += 200 * (man.scale / 100) * game_state.master_scale

        else:  # moving right
            if man.xvc <= 10.0 * (man.scale / 100) * game_state.master_scale:

                man.xf += 200 * (man.scale / 100) * game_state.master_scale

            else:
                man.xf += 20 * (man.scale / 100) * game_state.master_scale
