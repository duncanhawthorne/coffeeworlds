import asyncio
import math
import pygame
import sys

import config
import connection_client_server as data
import input_handler
import pygame_setup
from components.bot import Bot
from components.cross import Cross
from components.ground import Ground
from components.gun import Gun
from components.man import Man
from components.other_player import OtherPlayer
from game_state import display, input_state, runtime, wasm, world
from sound import play_size_change_sample, play_tone, stop_tone
from utils import distance, find_empty_position, make_collision_array, scr_pos

if not pygame.font:
    print("Warning, fonts disabled")


class _LocalState:
    def __init__(self) -> None:
        self.blurcount = 0
        self.background = None


_local_state = _LocalState()


def _setup_background() -> None:
    _local_state.background = pygame.Surface(display.canvas.get_size())
    _local_state.background = (
        _local_state.background.convert()
    )  # hack. i use convert instead of convert_alpha to let me later set whole surface alpha. damn you pygame for not letting me do this when surface has per pixel alpha
    _local_state.background.fill((250, 250, 250))

    # x=0
    # y=0

    display.blurring = True
    display.blur = 0
    # if blurring:
    # 	display.blur = 1
    # else:
    # 	display.blur = 0


def _setup_map() -> None:
    scene = config.SCENE
    if scene == config.TRANSPARENT_MASK_SCENE:  # hack for ease
        display.needs_mask = True  # unless we are doing blurring, may as well leave as True, but really depends on whether front background is transparent, or a pattern. transparent needs mask
    else:
        display.needs_mask = False  # hack
    world.front = Ground("map" + scene + "front.png")
    if not display.needs_mask:
        world.front.original1 = world.front.original1.convert()
    world.back = Ground("map" + scene + "back.png")

    # front.blur = 1

    world.front.back = world.back
    world.back.front = world.front

    world.back.scale = config.MAP_SCALE
    world.front.scale = world.back.scale
    # these are 4800,6400 for map1,map2


def _setup_players() -> None:
    world.man = Man("man.png")
    input_state.focused = world.man
    world.man.scale = config.DEFAULT_PLAYER_SCALE  # or man.scale/6
    world.man.name = data.name
    world.man.title = world.man

    all_bots = list(Bot("man.png") for _ in range(config.NUM_BOTS))
    for bot, suffix in zip(all_bots, ["-", "1", "2", "3"]):
        bot.scale = config.DEFAULT_BOT_SCALE
        bot.name = data.name + "bot" + suffix

    world.home = [world.man]

    # bots_enabled = input("Bots on (experimental)? (y/N)  ")
    bots_enabled = "n"
    if bots_enabled == "y":  # ie bots turned on
        world.bots = all_bots[0]
    else:
        world.bots = []
    for bot in world.bots:
        bot.title = "bot"
        world.home.append(bot)

    world.opponents = list(OtherPlayer("man.png") for _ in range(config.NUM_OPPONENTS))
    world.players = []
    for home_player in world.home:
        world.players.append(home_player)
    for opponent in world.opponents:
        world.players.append(opponent)

    for player in world.players:
        player.set_gun_0("gun0.png")
        player.set_gun_1("gun1.png")
        player.set_gun_2("gun2.png")
        player.set_gun_3("gun3.png")
        player.set_gun_4("gun4.png")
        # player.setBullet()

        player.set_hook()  # needed for other thread#for bots to have
        # if not player is clone:
        player.set_flag("flag.png")  # just want the network version of this for the bot
        player.set_cross()  # for the purposes of hooking, everything needs a cross

        player.gun = player.gunlist[0][0]
        player.b = player.gunlist[0][1][0]


def _setup_world_objects() -> None:
    world.grounds = [
        world.back,
        world.man,
    ]  # had bot in, but now he is on the network so doesnt need to be on grounds
    for bot in world.bots:
        world.grounds.append(bot)
    for ground in world.grounds:
        ground.array = make_collision_array(ground.image)

    input_state.gun_for_motion_tracking = Gun(
        "blank.png"
    )  # hack # there is inherent circularity in the way we choose the screen center, based on the mouse position, which can only be found relative to other objects by knowing the screen center. therefore we make a dummy image (hopefully drawn at the bottom) to resolve this, by being able to reference something else
    input_state.gun_for_motion_tracking.parent = world.man
    input_state.gun_for_motion_tracking.gunnumber = 0
    # gunformotiontracking.original2, gunformotiontracking.rect2 = load_image("blank.png", None)#dont need this as not rendered

    world.hearts = list(Ground("heart.png", "heartempty.png") for _ in range(8))

    world.cursor = Cross("cross.png")
    world.cursor.title = "cursor"
    world.cursor.parent = world.man


def _setup_draw_list() -> None:
    ##start

    display.d_sprite_list = [world.front]
    for heart in world.hearts:
        display.d_sprite_list.append(heart)

    display.d_sprite_list += [world.man.flag, world.man.hook]
    for gun_index in range(len(world.man.gunlist)):
        if gun_index != 4:  # remove the clone
            for item in world.man.gunlist[gun_index][1]:
                display.d_sprite_list.append(item)  # ie the bullets
    display.d_sprite_list += [world.man.gunlist[0][0]]
    display.d_sprite_list += [world.man]

    for bot in world.bots:
        display.d_sprite_list += [bot.flag]
        for gun_index in range(len(bot.gunlist)):
            if gun_index != 4:  # removes the clone#hack
                for item in bot.gunlist[gun_index][1]:
                    display.d_sprite_list.append(item)  # ie the bullets
        display.d_sprite_list += [bot.gunlist[0][0]]
        display.d_sprite_list += [bot]

    display.d_sprite_list.append(world.cursor)

    ###end


def _setup_update_list() -> None:
    ####start

    display.sprite_list = [world.back]
    display.sprite_list.append(input_state.gun_for_motion_tracking)

    display.sprite_list += [world.man, world.man.flag]
    display.sprite_list += [world.man.hook, world.man.cross]

    for item in world.man.gunlist:
        display.sprite_list.append(item[0])  # ie the guns

    for gun_index in range(len(world.man.gunlist)):
        for item in world.man.gunlist[gun_index][1]:
            display.sprite_list.append(item)  # ie the bullets

    for bot in world.bots:
        display.sprite_list += [bot, bot.flag]

    for bot in world.bots:
        for item in bot.gunlist:
            display.sprite_list.append(item[0])  # ie the guns

        for gun_index in range(len(bot.gunlist)):
            for item in bot.gunlist[gun_index][1]:
                display.sprite_list.append(item)  # ie the bullets

    display.sprite_list.append(world.front)
    for heart in world.hearts:
        display.sprite_list.append(heart)

    display.sprite_list.append(world.cursor)

    ###end


def _spawn_entities() -> None:
    # this needs to be done first to allow the find_empty test to come up with REAL empty places
    #########hack
    world.man.fixed.x = world.man.x
    world.man.fixed.y = world.man.y
    (
        input_state.gun_for_motion_tracking.xrectfixed,
        input_state.gun_for_motion_tracking.yrectfixed,
    ) = input_state.gun_for_motion_tracking.rect.center

    input_state.mpx, input_state.mpy = display.window_to_canvas_pos(
        pygame.mouse.get_pos()
    )
    world.man.init.x, world.man.init.y = find_empty_position(world.front)
    world.man.x = world.man.init.x
    world.man.y = world.man.init.y

    world.man.fixed.x = world.man.x
    world.man.fixed.y = world.man.y
    (
        input_state.gun_for_motion_tracking.xrectfixed,
        input_state.gun_for_motion_tracking.yrectfixed,
    ) = input_state.gun_for_motion_tracking.rect.center

    for sprite in display.sprite_list:
        sprite.update()
    for sprite in display.sprite_list:
        sprite.update()
    ########end of hack

    for item in world.home:
        item.init.x, item.init.y = find_empty_position(world.front)
        item.x = item.init.x
        item.y = item.init.y

    for heart_piece in world.hearts:
        heart_piece.x, heart_piece.y = find_empty_position(world.front)


def _play_size_change_sound() -> None:
    if True:  # wasm branch
        if world.man.modifiedscale == 1:
            if runtime.while_count % 2 == 0:
                play_tone(800 * (config.DEFAULT_PLAYER_SCALE / world.man.scale) ** 0.5)
        else:
            stop_tone()
        return

    try:
        if runtime.while_count % 2 == 0:  # and 1 == 2:
            if world.man.modifiedscale == 1:
                play_size_change_sample(world.man.sound, world.man.scale)
    except Exception:
        pass  # if you dont have numeric


def _apply_gravity_and_hook_forces() -> None:
    # this should probably be moved inside update
    for player in world.opponents:
        player.b.yf += 22 * player.scale / 100 * world.master_scale

    world.man.yf += 22 * world.man.scale / 100 * world.master_scale  # gravity

    world.man.b.yf += 22 * world.man.scale / 100 * world.master_scale

    world.man.clone.yf += 22 * world.man.clone.scale / 100 * world.master_scale

    # current state, force exerted on bots, but force overridden as use absolute velocities
    # used to be opponents, but now want to look out for "man"'s hook hitting bots#it will send a force now to the other opponents, but this will be ignored
    for player in world.players:
        if (
            player in world.grounds
            and player.hook.weregoing == 1
            and player.hook.pressingbutton3 == 1
            and player.hook.framecount == player.maxframe
        ):
            for home_player in world.home:
                if (
                    home_player is not player  # so you dont hook yourself
                    and home_player.rect.collidepoint(
                        *scr_pos(player.cross.x, player.cross.y)
                    )
                ):
                    # print "initiate force"
                    player.hook.distance = distance(player.cross, player)
                    home_player.yf -= (
                        0.4
                        * player.hook.distance
                        * math.cos(player.hook.angle)
                        * (player.scale / 100)
                        / (home_player.scale / 100)
                    )
                    home_player.xf -= (
                        0.4
                        * player.hook.distance
                        * math.sin(player.hook.angle)
                        * (player.scale / 100)
                        / (home_player.scale / 100)
                    )


async def _check_and_execute_quit() -> None:
    if wasm or not runtime.going_down_for_quit:
        return
    while data.cleanup_still_in_progress():
        pygame.event.pump()
        await asyncio.sleep(0.05)
    pygame.quit()
    sys.exit()


def _save_entity_positions() -> None:
    world.man.fixed.x = world.man.x
    world.man.fixed.y = world.man.y
    world.man.clone.fixed.x = world.man.clone.x
    world.man.clone.fixed.y = world.man.clone.y

    (
        input_state.gun_for_motion_tracking.xrectfixed,
        input_state.gun_for_motion_tracking.yrectfixed,
    ) = input_state.gun_for_motion_tracking.rect.center


async def _update_game() -> None:
    _play_size_change_sound()

    # time.sleep(0.016)

    _apply_gravity_and_hook_forces()

    input_handler.handle_input(pygame.event.get())
    await _check_and_execute_quit()

    _save_entity_positions()

    # lasttime = time.time()##########################################################

    for bot in world.bots:
        bot.preupdate()
    for sprite in display.sprite_list:
        # lasttime = time.time()
        # print sprite.pyname()
        sprite.update()
        # frame_lag = (time.time() - lasttime)*60
        # print frame_lag

    # frame_lag += (time.time() - lasttime)*60###############################################
    # if runtime.while_count % 20 == 0:
    # 	print frame_lag /20
    # 	frame_lag = 0


def _draw_frame() -> None:
    if display.blur == 1:
        display.blur = 2
        _local_state.blurcount = runtime.while_count
    if display.blur == 2:
        if runtime.while_count - _local_state.blurcount > 150:
            display.blur = 0

    if display.needs_mask:
        if display.blur == 2:
            _local_state.background.set_alpha(100)
            display.canvas.blit(_local_state.background, (0, 0))
        else:
            _local_state.background.set_alpha(250)
            display.canvas.blit(_local_state.background, (0, 0))

    for sprite in display.d_sprite_list:
        display.canvas.blit(sprite.image, sprite.rect)

    if display.canvas is not display.screen:
        offset_x, offset_y, scaled_w, scaled_h = display.viewport_rect
        window_w, window_h = display.screen.get_size()
        if scaled_w != window_w or scaled_h != window_h:
            display.screen.fill((0, 0, 0))

        if (scaled_w, scaled_h) == display.canvas.get_size():
            display.screen.blit(display.canvas, (offset_x, offset_y))
        else:
            if display.scaled_surface is None:
                display.scaled_surface = pygame.Surface(
                    (scaled_w, scaled_h)
                ).convert()
            pygame.transform.smoothscale(
                display.canvas, (scaled_w, scaled_h), display.scaled_surface
            )
            display.screen.blit(display.scaled_surface, (offset_x, offset_y))

    pygame.display.flip()

    # pygame.display.set_caption(str(int(display.clock.get_fps())))
    # print (time.time() - lasttime)*60

    # print display.clock.get_fps()


async def _run_game() -> None:
    game_clock = pygame.time.Clock()
    runtime.while_count = 0

    # speed checks:
    # input: 0
    # updating : 0.8
    # blitting: 0.1
    # flipping: 0.1

    while True:  # THIS RUNS EVERY FRAME, and includes all of the game logic
        await asyncio.sleep(0)

        # print input_state.mpx
        # print area.width
        # print pygame.display.Info().current_w
        # print pygame.display.Info().current_h
        # area = display.screen.get_rect()
        runtime.while_count += 1
        # masterscale controls the map zooming in and out.#turned off when commented out, ie leave the masterscale at 1, revert to specific case
        # masterscale = 6/(man.scale/30 + 5)#this gives a combination of map changing size and player changing size
        # masterscale = 1/(man.scale/30)#this makes the man always stay the same size, and jsut hte map scales
        # print masterscale

        # data._transfer_data()
        await _update_game()
        _draw_frame()
        game_clock.tick(60)


if __name__ == "__main__":
    runtime.while_count = 0

    pygame_setup.initialize()

    _setup_background()

    _setup_map()

    _setup_players()

    _setup_world_objects()

    _setup_draw_list()

    _setup_update_list()

    _spawn_entities()

    data.initial_and_ongoing_transfer()  # get initial data from server, including other players

    # focused = clone

    # print man.rect

    asyncio.run(_run_game())
