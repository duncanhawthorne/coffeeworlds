"""Application entry point, world initialization, and main game loop."""

import asyncio
import pygame
import sys

import connection_client_server as data
import input_handler
import pygame_setup
from display import display
from game_state import runtime, wasm
from world import world

BLUR_DURATION_FRAMES = 150
BLUR_MASK_ALPHA = 100
DEFAULT_MASK_ALPHA = 250
TARGET_FPS = 60


class _LocalState:
    """Module-private rendering state (blur timer and mask background surface)."""

    def __init__(self) -> None:
        self.blur_start_frame = 0
        self.background: pygame.Surface | None = None


_local_state = _LocalState()


def _setup_background() -> None:
    """Create the semi-transparent background mask used for motion-blur trails."""
    # hack. use convert instead of convert_alpha to let later set whole surface alpha. pygame doesn't allow to do this when surface has per pixel alpha
    _local_state.background = pygame.Surface(display.canvas.get_size()).convert()
    _local_state.background.fill((250, 250, 250))

    display.blurring = True
    display.blur = display.BLUR_OFF


async def _check_and_execute_quit() -> None:
    """On desktop, wait for network cleanup and exit cleanly when a quit has been requested."""
    if wasm or not runtime.going_down_for_quit:
        return
    while data.cleanup_still_in_progress():
        pygame.event.pump()
        await asyncio.sleep(0.05)
    pygame.quit()
    sys.exit()


async def _update_game() -> None:
    """Process input events, update the camera, and advance all sprites by one tick."""
    input_handler.handle_input(pygame.event.get())
    await _check_and_execute_quit()

    display.update_camera()
    for sprite in world.update_list:
        sprite.update()


def _draw_frame() -> None:
    """Update blur state, render all sprites onto the logical canvas, and flip the display."""
    if display.blur == display.BLUR_REQUESTED:
        display.blur = display.BLUR_ACTIVE
        _local_state.blur_start_frame = runtime.while_count
    elif (
        display.blur == display.BLUR_ACTIVE
        and runtime.while_count - _local_state.blur_start_frame > BLUR_DURATION_FRAMES
    ):
        display.blur = display.BLUR_OFF

    if display.needs_mask:
        _local_state.background.set_alpha(
            BLUR_MASK_ALPHA
            if display.blur == display.BLUR_ACTIVE
            else DEFAULT_MASK_ALPHA
        )
        display.canvas.blit(_local_state.background, (0, 0))

    for sprite in world.draw_list:
        sprite.render()
        display.canvas.blit(sprite.image, sprite.rect)

    _present_canvas()
    pygame.display.flip()


def _present_canvas() -> None:
    """Scale and letterbox display.canvas onto display.screen when their sizes differ."""
    if display.canvas is display.screen:
        return

    rect = display.viewport_rect
    if rect.size != display.screen.get_size():
        display.screen.fill((0, 0, 0))

    if rect.size == display.canvas.get_size():
        display.screen.blit(display.canvas, rect.topleft)
    else:
        if display.scaled_surface is None:
            display.scaled_surface = pygame.Surface(rect.size).convert()
        pygame.transform.smoothscale(display.canvas, rect.size, display.scaled_surface)
        display.screen.blit(display.scaled_surface, rect.topleft)


async def _run_game() -> None:
    """Run the async 60 FPS main loop (yielding each frame for pygbag/WASM compatibility)."""
    game_clock = pygame.time.Clock()
    runtime.while_count = 0

    while True:  # THIS RUNS EVERY FRAME, and includes all of the game logic
        await asyncio.sleep(0)

        runtime.while_count += 1
        await _update_game()
        _draw_frame()
        game_clock.tick(TARGET_FPS)


def main() -> None:
    """Initialize Pygame, set up the world, start network sync, and launch the game loop."""

    pygame_setup.initialize()
    _setup_background()
    world.initialize()

    data.initial_and_ongoing_transfer()  # get initial data from server, including other players
    asyncio.run(_run_game())


if __name__ == "__main__":
    main()
