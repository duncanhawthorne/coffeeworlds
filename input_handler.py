from __future__ import annotations

import math
import platform

import pygame
from pygame import Vector2
from pygame.locals import (
    K_ESCAPE,
    K_SPACE,
    KEYDOWN,
    KEYUP,
    MOUSEBUTTONDOWN,
    MOUSEBUTTONUP,
    QUIT,
    K_a,
    K_d,
    K_f,
    K_q,
    K_r,
    K_s,
    K_w,
)

import connection_client_server as data
from components.beam import Beam
from game_state import display, input_state, runtime, wasm, world
from protocol import FLAG_RETURN, NAME
from sound import (
    changegun,
    clone,
    explode,
    fire,
    gotlife,
    hookfire,
    initialize_audio,
    jump,
    pistolfire,
)
from utils import distance, find_angle, real_pos


class _LocalState:
    def __init__(self) -> None:
        self.pressinga = 0
        self.pressingd = 0
        self.pressing_button3 = False
        self.tmpcount = 0


_local_state = _LocalState()


def _handle_keydown(event: pygame.event.Event, man: object) -> None:
    if event.key == K_f:
        if wasm:
            doc = platform.window.document
            if doc.fullscreenElement:
                doc.exitFullscreen()
                display.fullscreen = False
            else:
                doc.documentElement.requestFullscreen()
                display.fullscreen = True
        elif not display.fullscreen:
            display.fullscreen = True
            pygame.event.set_grab(True)
            display.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            display.update_viewport()
        else:
            display.fullscreen = False
            pygame.event.set_grab(False)
            display.screen = pygame.display.set_mode(
                display.small_resolution, pygame.RESIZABLE
            )
            display.update_viewport()
    if event.key == K_r:  # reset key
        for flag in man.flag_bag:
            # print "flag dropped"
            man.flag_bag.remove(flag)
            if data.client_server_sock is not None:
                data._send_update(FLAG_RETURN, {NAME: flag.parent.name})
        gotlife.play(0)
        man.pos.update(man.init)
        man.v.update(0, 0)
        man.modified.update(1, 1)
        man.projectile.modified.update(1, 1)

        for itemtmp in man.gun_list[0].projectiles:
            itemtmp.has_hit = True

        man.gun_list[1].gun.projectile.has_hit = True

        man.scale = 30
        man.hit_sides.reset()
        _local_state.pressing_button3 = False
        man.hook.pressing_button3 = False
        man.jump_count = 0

        if display.blurring:
            display.blur = 1
    if event.key == K_w:
        man.scale_increment = +5
        man.modified_scale = 1
    elif event.key == K_s:
        if man.scale > 5:
            man.scale_increment = -5
        man.modified_scale = 1
    elif event.key == K_a:
        _local_state.pressinga = 1
    elif event.key == K_d:
        _local_state.pressingd = 1
    elif event.key == K_SPACE:
        if man.jump_count == 0 or man.jump_count == 1:
            jump.play(0)
            man.modified.y = 1
            if man.vc.y >= 0:  # ie going down#to allow double jumping
                man.v.y = -220 * (man.scale / 100)
            else:
                man.v.y += -220 * (man.scale / 100)
            man.jump_count += 1


def _handle_mousedown(event: pygame.event.Event, man: object) -> None:
    if event.button in (4, 5) and man is world.man:
        changegun.play(0)
        delta = 1 if event.button == 4 else -1
        man.select_weapon(man.scroll + delta)
    if event.button == 1:
        if (
            input_state.focused == world.man.clone
        ):  # needs to above where it is set to be man.clone
            world.cursor.parent = world.man
            world.cursor.invalidate_render_cache()  # hack to make colors update
            explode.play(0)
            world.man.clone.scale_increment = 0
            world.man.clone.state = 0

            world.man.clone.hook.were_going = False
            world.man.clone.hook.pressing_button3 = False
            for playertmp in world.opponents + world.home:
                if (
                    distance(playertmp.pos, world.man.clone.pos) <= 80
                ):  # so no advantage to scaling
                    if (
                        not [playertmp, world.man] in world.list_of_deaths
                    ):  # only add new deaths.
                        world.list_of_deaths.append([playertmp, world.man])
            display.d_sprite_list.remove(world.man.clone)
            display.d_sprite_list.remove(world.man.clone.hook)
            input_state.focused = world.man
            input_state.gun_for_motion_tracking.parent = input_state.focused

        if man is world.man:
            weapon_index = man.scroll % len(man.gun_list)
            if weapon_index == 0:
                for itemtmp in man.gun_list[0].projectiles:
                    man.projectile = itemtmp
                    if man.projectile.has_hit:  # make sure in sync
                        man.fire_bullet(500, False, pistolfire)
                        break
            elif weapon_index == 1:
                if man.projectile.has_hit:  # make sure in sync
                    man.fire_bullet(200, True, fire)
            elif weapon_index == 2:
                man.gun_list[2].gun.laser0.on = True
            elif weapon_index == 3:
                man.gun_list[3].gun.flame.on = True
            elif weapon_index == 4:
                clone.play(0)
                world.cursor.parent = world.man.clone
                world.cursor.invalidate_render_cache()  # hack to make colors update
                display.d_sprite_list.append(man.clone)
                display.d_sprite_list.append(man.clone.hook)
                man.clone.pos.update(man.pos)
                man.clone.scale = man.scale
                man.clone.v.update(0, 0)
                man.clone.modified.update(1, 1)
                man.clone.state = 1
                man.hook.were_going = False
                man.hook.pressing_button3 = False
                man.scale_increment = 0
                input_state.gun_for_motion_tracking.parent = man.clone
                input_state.focused = man.clone
    if event.button == 3:
        _local_state.pressing_button3 = True
        man.hook.pressing_button3 = True


def _update_hook(man: object) -> None:
    if _local_state.pressing_button3:
        if _local_state.tmpcount == 0:  # set it up, one time only, but on every click
            tmpangle = find_angle(man.pos, real_pos(input_state.mouse_pos))
            steps = int(70 * man.scale / 32)
            if steps > 0:
                hookfire.play(0)
            hit, hit_point, _, _ = Beam.raycast(man.pos, tmpangle, steps)
            if hit_point is not None:
                man.cross.pos.update(hit_point)
            if hit:
                man.hook.were_going = True
                man.cross.hooked_object = (
                    input_state.is_black_object
                )  # this is useful is the object moves, so the hook can stay stuck to the relative part
                man.cross.relative = man.cross.pos - input_state.is_black_object.pos
                man.cross.pos.update(man.cross.relative + man.cross.hooked_object.pos)
            elif steps > 0:
                man.hook.were_going = False

            _local_state.tmpcount = 1  # so we dont redo the setup
        if (
            man.hook.were_going and man.hook.frame_count == man.hook.max_frame
        ):  # check this every click, every fraction of hold, but only act on good clikcs
            man.cross.pos.update(
                man.cross.relative + man.cross.hooked_object.pos
            )  # in case hookedobject has moved
            man.hook.distance = distance(man.pos, man.cross.pos)
            man.force.y += (
                0.4 * man.hook.distance * math.cos(man.hook.angle) * (man.scale / 100)
            )  # not perfect, should be hookdistance-man.width. ie hook from closest side of man, not from center

            man.force.x += (
                0.4 * man.hook.distance * math.sin(man.hook.angle) * (man.scale / 100)
            )
    else:  # ie stopped pressing button3
        hookfire.stop()
        _local_state.tmpcount = 0  # so allow to go back into the setup
        man.hook.frame_count = 1


def _apply_horizontal_force(man: object, direction: int) -> None:
    if direction * man.vc.x <= 10.0 * (man.scale / 100):
        man.force.x += direction * 200 * (man.scale / 100)
    else:  # maximum speed
        man.force.x += direction * 20 * (man.scale / 100)


def _apply_movement(man: object) -> None:
    if _local_state.pressinga == 1:
        _apply_horizontal_force(man, -1)
    if _local_state.pressingd == 1:
        _apply_horizontal_force(man, 1)


def handle_input(events: list[pygame.event.Event]) -> None:
    man = input_state.focused
    input_state.hitter = man
    input_state.mouse_pos.update(display.window_to_canvas_pos(pygame.mouse.get_pos()))
    if man.scale < 5:  # provides minimum scaling
        man.scale_increment = 0
    for event in events:
        if wasm and event.type in (KEYDOWN, MOUSEBUTTONDOWN):
            initialize_audio()
        if event.type == pygame.VIDEORESIZE and not wasm and not display.fullscreen:
            display.small_resolution = event.size
            display.screen = pygame.display.set_mode(
                display.small_resolution, pygame.RESIZABLE
            )  # event.size gives the size of the resized window as a rect
            display.update_viewport()
        if not wasm and (
            event.type == QUIT
            or (event.type == KEYDOWN and event.key == K_q)
            or (event.type == KEYDOWN and event.key == K_ESCAPE)
        ):
            runtime.going_down_for_quit = True
            return
        if event.type == KEYDOWN:
            _handle_keydown(event, man)
        elif event.type == MOUSEBUTTONDOWN:
            _handle_mousedown(event, man)
        elif event.type == KEYUP:
            if event.key == K_w or event.key == K_s:
                man.scale_increment = 0
                man.modified_scale = 0
            elif event.key == K_a:
                _local_state.pressinga = 0
            elif event.key == K_d:
                _local_state.pressingd = 0
        elif event.type == MOUSEBUTTONUP:
            if event.button == 3:
                _local_state.pressing_button3 = False
                man.hook.pressing_button3 = False

            if event.button == 1:
                if input_state.focused is world.man:
                    input_state.focused.gun_list[3].gun.flame.on = (
                        False  # cant just check man, but man only gets updated at top of this routine
                    )
    _update_hook(man)
    _apply_movement(man)
