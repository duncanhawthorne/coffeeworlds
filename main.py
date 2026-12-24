"""Application entry point, world initialization, and main game loop."""

import asyncio
import sys
import time

import pygame

import input_handler
import network
from display import display
from runtime import runtime, wasm
from world import world

TARGET_FPS = 60


async def _check_and_execute_quit() -> None:
    """On desktop, wait for network cleanup and exit cleanly when a quit has been requested."""
    if wasm or not runtime.going_down_for_quit:
        return
    while network.cleanup_still_in_progress():
        pygame.event.pump()
        await asyncio.sleep(0.05)
    pygame.quit()
    sys.exit()


async def _update_game() -> None:
    """Process input events, sync network state, update the camera, and advance all sprites by one tick."""
    input_handler.handle_input(pygame.event.get())
    network.poll()
    await _check_and_execute_quit()

    display.update_camera()
    world.update()


async def _run_game() -> None:
    """Run the async 60 FPS main loop with unified async frame pacing across desktop and WASM."""
    frame_duration = 1 / TARGET_FPS
    next_frame = time.perf_counter()
    runtime.while_count = 0

    while True:  # THIS RUNS EVERY FRAME, and includes all of the game logic
        runtime.while_count += 1
        await _update_game()
        display.draw_frame(world.draw_list)

        next_frame += frame_duration
        sleep_time = next_frame - time.perf_counter()
        if sleep_time > 0:
            await asyncio.sleep(sleep_time)
        else:
            next_frame = time.perf_counter()
            await asyncio.sleep(0)


def main() -> None:
    """Connect to the server, initialize Pygame, set up the world, and launch the game loop."""

    network.connect()
    display.initialize()
    world.initialize()

    network.initial_and_ongoing_transfer()  # get initial data from server, including other players
    asyncio.run(_run_game())


if __name__ == "__main__":
    main()
