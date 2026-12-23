"""Application entry point, world initialization, and main game loop."""

import asyncio
import pygame
import sys

import config
import connection_client_server as data
import input_handler
import pygame_setup
from components.bot import Bot
from components.cross import Cross
from components.ground import Ground
from components.heart import Heart
from components.man import Man
from components.other_player import OtherPlayer
from game_state import display, input_state, runtime, wasm
from world import world
from utils import make_collision_array

NUM_HEARTS = 8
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


def _setup_map() -> None:
    """Load the visual map (drawn on screen) and collision map (used for hit testing)."""
    scene = config.SCENE
    # hack for ease: unless we are doing blurring, may as well leave as True,
    # but really depends on whether front background is transparent, or a pattern. transparent needs mask
    display.needs_mask = scene == config.TRANSPARENT_MASK_SCENE
    world.visual_map = Ground(f"map{scene}front.png")
    if not display.needs_mask:
        world.visual_map.original = world.visual_map.original.convert()
    world.collision_map = Ground(f"map{scene}back.png")

    # Both maps share the same world-space width (4800px; 6400px for map2) so collision and visuals align 1:1
    world.collision_map.scale = config.MAP_SCALE
    world.visual_map.scale = config.MAP_SCALE


def _setup_players() -> None:
    """Create the local player, optional bots, and pre-allocated opponent pool with equipment."""
    world.man = Man("man.png")
    input_state.focused = world.man
    world.man.name = data.name

    # bots_enabled = input("Bots on (experimental)? (y/N)  ")
    bots_enabled = "n"
    if bots_enabled == "y":  # ie bots turned on
        all_bots = [Bot("man.png") for _ in range(config.NUM_BOTS)]
        for bot, suffix in zip(all_bots, ["-", "1", "2", "3"]):
            bot.scale = config.DEFAULT_BOT_SCALE
            bot.name = f"{data.name}bot{suffix}"
        world.bots = [all_bots[0]]
    else:
        world.bots = []
    world.man_and_bots = [world.man, *world.bots]

    # Pre-allocate opponent slots on the main thread so their Pygame surfaces are
    # loaded safely before the background network thread activates them on join.
    if data.is_server_connected():
        world.potential_opponents = [
            OtherPlayer("man.png") for _ in range(config.NUM_OPPONENTS)
        ]
    else:
        world.potential_opponents = []
    world.players = [*world.man_and_bots, *world.potential_opponents]

    for player in world.players:
        player.setup_equipment()


def _setup_world_objects() -> None:
    """Build collision arrays for solid surfaces and create health pickups and the aiming cursor."""
    world.solids = [world.collision_map, world.man, *world.bots]
    for solid in world.solids:
        solid.array = make_collision_array(solid.image)

    world.hearts = [Heart("heart.png", "heartempty.png") for _ in range(NUM_HEARTS)]

    world.cursor = Cross("cross.png")
    world.cursor.parent = world.man


def _setup_draw_list() -> None:
    """Assemble display.draw_list in back-to-front rendering order."""
    display.draw_list = [world.visual_map, *world.hearts]
    display.draw_list.extend(world.man.sprites_to_draw())
    for bot in world.bots:
        display.draw_list.extend(bot.sprites_to_draw(include_hook=False))
    display.draw_list.append(world.cursor)


def _setup_update_list() -> None:
    """Assemble display.update_list in physics update order (map first, then parents before children)."""
    display.update_list = [world.collision_map]
    display.update_list.extend(world.man.sprites_to_update())
    for bot in world.bots:
        display.update_list.extend(bot.sprites_to_update(include_hook=False))
    display.update_list.extend([world.visual_map, *world.hearts, world.cursor])


def _warmup_world() -> None:
    """Run an initial camera/update/render pass so world.collision_map.rect is scaled and centered."""
    # world.collision_map.rect starts unscaled from load_image(), so initialize
    # camera_center and run update_list (which scales and centers
    # world.collision_map.rect) before find_empty_position() tests against the real map.
    input_state.mouse_pos.update(display.window_to_canvas_pos(pygame.mouse.get_pos()))
    display.update_camera()

    # Temporary position for the warm-up pass (overwritten by _spawn_entities())
    world.man.spawn_pos.update(world.visual_map.find_empty_position())
    world.man.pos.update(world.man.spawn_pos)
    display.update_camera()

    for _ in range(2):
        for sprite in display.update_list:
            sprite.update()
            sprite.render()
    # Now that world.collision_map.rect is scaled and positioned, can place entities in real empty spots


def _spawn_entities() -> None:
    """Place local players, bots, and health pickups at valid empty positions on the map."""
    for item in world.man_and_bots:
        item.spawn_pos.update(world.visual_map.find_empty_position())
        item.pos.update(item.spawn_pos)

    for heart_piece in world.hearts:
        heart_piece.pos.update(world.visual_map.find_empty_position())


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
    for sprite in display.update_list:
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

    for sprite in display.draw_list:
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
    _setup_map()
    _setup_players()
    _setup_world_objects()
    _setup_draw_list()
    _setup_update_list()
    _warmup_world()
    _spawn_entities()

    data.initial_and_ongoing_transfer()  # get initial data from server, including other players
    asyncio.run(_run_game())


if __name__ == "__main__":
    main()
