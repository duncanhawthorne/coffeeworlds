"""Application entry point, world initialization, and main game loop."""

import asyncio
import pygame
import sys

import connection_client_server as data
import input_handler
from display import display
from game_state import runtime, wasm
from world import world

TARGET_FPS = 60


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


async def _run_game() -> None:
    """Run the async 60 FPS main loop (yielding each frame for pygbag/WASM compatibility)."""
    game_clock = pygame.time.Clock()
    runtime.while_count = 0

    while True:  # THIS RUNS EVERY FRAME, and includes all of the game logic
        await asyncio.sleep(0)

        runtime.while_count += 1
        await _update_game()
        display.draw_frame(world.draw_list)
        game_clock.tick(TARGET_FPS)


def main() -> None:
    """Initialize Pygame, set up the world, start network sync, and launch the game loop."""

    display.initialize()
    world.initialize()

    data.initial_and_ongoing_transfer()  # get initial data from server, including other players
    asyncio.run(_run_game())


if __name__ == "__main__":
    main()
