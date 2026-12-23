from __future__ import annotations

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
from display import display
from runtime import runtime, wasm
from world import world
from protocol import FLAG_RETURN, NAME
from sound import changegun, initialize_audio


class InputState:
    def __init__(self) -> None:
        self.mouse_pos = Vector2(0, 0)
        self.hitter = None
        self.focused = None


input_state = InputState()


class _LocalState:
    def __init__(self) -> None:
        self.pressing_a = 0
        self.pressing_d = 0


_local_state = _LocalState()


def _reset_player(man: object) -> None:
    def _return_flag(flag: object) -> None:
        if data.client_server_sock is not None:
            data._send_update(FLAG_RETURN, {NAME: flag.parent.name})

    man.reset(on_flag_dropped=_return_flag)


def _handle_keydown(event: pygame.event.Event, man: object) -> None:
    if event.key == K_f:
        display.toggle_fullscreen()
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
        man.cycle_weapon(delta)
    if event.button == 1:
        if (
            input_state.focused == world.man.clone
        ):  # needs to above where it is set to be man.clone
            world.man.detonate_clone()
        if man is world.man:
            man.fire_weapon()
    if event.button == 3:
        man.hook.start_firing()


def handle_input(events: list[pygame.event.Event]) -> None:
    man = input_state.focused
    input_state.hitter = man
    input_state.mouse_pos.update(display.window_to_canvas_pos(pygame.mouse.get_pos()))
    man.clamp_min_scale()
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
                    # Check input_state.focused rather than man, since an earlier event
                    # in this batch may have spawned or detonated the clone and changed focus.
                    input_state.focused.stop_firing_weapon()
    man.hook.update_input()
    if _local_state.pressing_a == 1:
        man.apply_horizontal_force(-1)
    if _local_state.pressing_d == 1:
        man.apply_horizontal_force(1)
