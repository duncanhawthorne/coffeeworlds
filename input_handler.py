from __future__ import annotations

import platform
import pygame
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
from game_state import display, input_state, runtime, wasm, world
from protocol import FLAG_RETURN, NAME
from sound import changegun, initialize_audio


class _LocalState:
    def __init__(self) -> None:
        self.pressing_a = 0
        self.pressing_d = 0


_local_state = _LocalState()


def _toggle_fullscreen() -> None:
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


def _reset_player(man: object) -> None:
    def _return_flag(flag: object) -> None:
        if data.client_server_sock is not None:
            data._send_update(FLAG_RETURN, {NAME: flag.parent.name})

    man.reset(on_flag_dropped=_return_flag)


def _handle_keydown(event: pygame.event.Event, man: object) -> None:
    if event.key == K_f:
        _toggle_fullscreen()
    if event.key == K_r:  # reset key
        _reset_player(man)
    if event.key == K_w:
        man.start_scaling(+5)
    elif event.key == K_s:
        man.start_scaling(-5)
    elif event.key == K_a:
        _local_state.pressing_a = 1
    elif event.key == K_d:
        _local_state.pressing_d = 1
    elif event.key == K_SPACE:
        man.jump()


def _handle_mousedown(event: pygame.event.Event, man: object) -> None:
    if event.button in (4, 5) and man is world.man:
        changegun.play(0)
        delta = 1 if event.button == 4 else -1
        man.select_weapon(man.scroll + delta)
    if event.button == 1:
        if (
            input_state.focused == world.man.clone
        ):  # needs to above where it is set to be man.clone
            world.man.detonate_clone()
        if man is world.man:
            man.fire_weapon()
    if event.button == 3:
        man.hook.start_firing()


def _apply_horizontal_force(man: object, direction: int) -> None:
    if direction * man.vel.x <= 10.0 * (man.scale / 100):
        man.force.x += direction * 200 * (man.scale / 100)
    else:  # maximum speed
        man.force.x += direction * 20 * (man.scale / 100)


def _apply_movement(man: object) -> None:
    if _local_state.pressing_a == 1:
        _apply_horizontal_force(man, -1)
    if _local_state.pressing_d == 1:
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
                man.stop_scaling()
            elif event.key == K_a:
                _local_state.pressing_a = 0
            elif event.key == K_d:
                _local_state.pressing_d = 0
        elif event.type == MOUSEBUTTONUP:
            if event.button == 3:
                man.hook.stop_firing()

            if event.button == 1:
                if input_state.focused is world.man:
                    input_state.focused.gun_list[3].gun.flame.on = (
                        False  # cant just check man, but man only gets updated at top of this routine
                    )
    man.hook.update_input()
    _apply_movement(man)
