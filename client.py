from __future__ import division, absolute_import, print_function

import math
import os
import sys
import time

import pygame
import six
from six.moves import input
from six.moves import range

import data
import game_state
import input_handler
import pygame_setup
from components.bot import Bot
from components.cross import Cross
from components.ground import Ground
from components.gun import Gun
from components.man import Man
from components.other_player import OtherPlayer
from utils import distance, find_empty, scr_pos

sys.path.append(os.path.split(sys.path[0])[0])

if not pygame.font:
    print("Warning, fonts disabled")

"""
A 2D sidescrolling shooter written in pygame
"""


class _LocalState:
    def __init__(self):
        self.blurcount = 0
        self.background = None


_local_state = _LocalState()


def _setup_background():
    _local_state.background = pygame.Surface(game_state.screen.get_size())
    _local_state.background = (
        _local_state.background.convert()
    )  # hack. i use convert instead of convert_alpha to let me later set whole surface alpha. damn you pygame for not letting me do this when surface has per pixel alpha
    _local_state.background.fill((250, 250, 250))

    # x=0
    # y=0

    game_state.blurring = True
    game_state.blur = 0
    # if blurring:
    # 	game_state.blur = 1
    # else:
    # 	game_state.blur = 0


def _setup_map():
    # set the map here
    scene = "3"
    if scene == "2":  # hack for ease
        game_state.needs_mask = 1  # unless we are doing blurring, may as well leave as 1, but really depennds on whether front background is transparent, or a pattern. transparent needs mask
    else:
        game_state.needs_mask = 0  # hack
    game_state.front = Ground("map" + scene + "front.png")
    game_state.back = Ground("map" + scene + "back.png")

    # front.blur = 1

    game_state.front.back = game_state.back
    game_state.back.front = game_state.front

    game_state.back.scale = 4800  # remember to change the scale above, for bodge test
    game_state.front.scale = game_state.back.scale
    # these are 4800,6400 for map1,map2


def _setup_players():
    game_state.man = Man("man.png")
    game_state.focused = game_state.man
    game_state.man.scale = 30  # or man.scale/6
    game_state.man.name = data.name
    game_state.man.title = game_state.man

    all_bots = list(Bot("man.png") for _ in range(4))
    for bot, suffix in zip(all_bots, ["-", "1", "2", "3"]):
        bot.scale = 50
        bot.name = data.name + "bot" + suffix

    game_state.home = [game_state.man]

    # bots_enabled = raw_input("Bots on (experimental)? (y/N)  ")
    bots_enabled = "n"
    if bots_enabled == "y":  # ie bots turned on
        game_state.bots = all_bots[0]
    else:
        game_state.bots = []
    for bot in game_state.bots:
        bot.title = "bot"
        game_state.home.append(bot)

    game_state.opponents = list(OtherPlayer("man.png") for _ in range(5))
    game_state.players = []
    for home_player in game_state.home:
        game_state.players.append(home_player)
    for opponent in game_state.opponents:
        game_state.players.append(opponent)

    for player in game_state.players:
        player.setGun0("gun0.png")
        player.setGun1("gun1.png")
        player.setGun2("gun2.png")
        player.setGun3("gun3.png")
        player.setGun4("gun4.png")
        # player.setBullet()

        player.setHook()  # needed for other thread#for bots to have
        # if not player is clone:
        player.setFlag("flag.png")  # just want the network version of this for the bot
        player.setCross()  # for the purposes of hooking, everything needs a cross

        player.gun = player.gunlist[0][0]
        player.b = player.gunlist[0][1][0]


def _setup_world_objects():
    game_state.grounds = [
        game_state.back,
        game_state.man,
    ]  # had bot in, but now he is on the network so doesnt need to be on grounds
    for bot in game_state.bots:
        game_state.grounds.append(bot)
    for ground in game_state.grounds:
        ground.array = pygame.surfarray.array2d(ground.image)

    game_state.gun_for_motion_tracking = Gun(
        "blank.png"
    )  # hack # there is inherent circularity in the way we choose the screen center, based on the mouse position, which can only be found relative to other objects by knowing the screen center. therefore we make a dummy image (hopefully drawn at the bottom) to resolve this, by being able to reference something else
    game_state.gun_for_motion_tracking.parent = game_state.man
    game_state.gun_for_motion_tracking.gunnumber = 0
    # gunformotiontracking.original2, gunformotiontracking.rect2 = load_image("blank.png", None)#dont need this as not rendered

    game_state.hearts = list(Ground("heart.png", "heartempty.png") for _ in range(8))

    game_state.cursor = Cross("cross.png")
    game_state.cursor.title = "cursor"
    game_state.cursor.parent = game_state.man


def _setup_draw_list():
    ##start

    game_state.d_sprite_list = [game_state.front]
    for heart in game_state.hearts:
        game_state.d_sprite_list.append(heart)

    game_state.d_sprite_list += [game_state.man.flag, game_state.man.hook]
    for gun_index in range(len(game_state.man.gunlist)):
        if gun_index != 4:  # remove the clone
            for item in game_state.man.gunlist[gun_index][1]:
                game_state.d_sprite_list.append(item)  # ie the bullets
    game_state.d_sprite_list += [game_state.man.gunlist[0][0]]
    game_state.d_sprite_list += [game_state.man]

    for bot in game_state.bots:
        game_state.d_sprite_list += [bot.flag]
        for gun_index in range(len(bot.gunlist)):
            if gun_index != 4:  # removes the clone#hack
                for item in bot.gunlist[gun_index][1]:
                    game_state.d_sprite_list.append(item)  # ie the bullets
        game_state.d_sprite_list += [bot.gunlist[0][0]]
        game_state.d_sprite_list += [bot]

    game_state.d_sprite_list.append(game_state.cursor)

    ###end


def _setup_update_list():
    ####start

    game_state.sprite_list = [game_state.back]
    game_state.sprite_list.append(game_state.gun_for_motion_tracking)

    game_state.sprite_list += [game_state.man, game_state.man.flag]
    game_state.sprite_list += [game_state.man.hook, game_state.man.cross]

    for item in game_state.man.gunlist:
        game_state.sprite_list.append(item[0])  # ie the guns

    for gun_index in range(len(game_state.man.gunlist)):
        for item in game_state.man.gunlist[gun_index][1]:
            game_state.sprite_list.append(item)  # ie the bullets

    for bot in game_state.bots:
        game_state.sprite_list += [bot, bot.flag]

    for bot in game_state.bots:
        for item in bot.gunlist:
            game_state.sprite_list.append(item[0])  # ie the guns

        for gun_index in range(len(bot.gunlist)):
            for item in bot.gunlist[gun_index][1]:
                game_state.sprite_list.append(item)  # ie the bullets

    game_state.sprite_list.append(game_state.front)
    for heart in game_state.hearts:
        game_state.sprite_list.append(heart)

    game_state.sprite_list.append(game_state.cursor)

    ###end


def _spawn_entities():
    # this needs to be done first to allow the find_empty test to come up with REAL empty places
    #########hack
    game_state.man.fixed.x = game_state.man.x
    game_state.man.fixed.y = game_state.man.y
    (
        game_state.gun_for_motion_tracking.xrectfixed,
        game_state.gun_for_motion_tracking.yrectfixed,
    ) = game_state.gun_for_motion_tracking.rect.center

    game_state.mpx, game_state.mpy = pygame.mouse.get_pos()
    game_state.man.init.x, game_state.man.init.y = find_empty(game_state.front)
    game_state.man.x = game_state.man.init.x
    game_state.man.y = game_state.man.init.y

    game_state.man.fixed.x = game_state.man.x
    game_state.man.fixed.y = game_state.man.y
    (
        game_state.gun_for_motion_tracking.xrectfixed,
        game_state.gun_for_motion_tracking.yrectfixed,
    ) = game_state.gun_for_motion_tracking.rect.center

    for sprite in game_state.sprite_list:
        sprite.update()
    for sprite in game_state.sprite_list:
        sprite.update()
    ########end of hack

    for item in game_state.home:
        item.init.x, item.init.y = find_empty(game_state.front)
        item.x = item.init.x
        item.y = item.init.y

    for heart_piece in game_state.hearts:
        heart_piece.x, heart_piece.y = find_empty(game_state.front)


def _play_size_change_sound():
    try:
        if game_state.while_count % 2 == 0:  # and 1 == 2:
            if game_state.man.modifiedscale == 1:
                game_state.man.sound.stop()
                for sound_index in range(len(game_state.man.sound.array)):
                    # print sound_index
                    # print array[sound_index]
                    game_state.man.sound.array[sound_index][0] = int(
                        4000
                        * math.sin(
                            sound_index / 220 * 2 * math.pi / game_state.man.scale * 240
                        )
                    )
                    game_state.man.sound.array[sound_index][1] = (
                        game_state.man.sound.array[sound_index][0]
                    )
                # print 1/220*2*math.pi/man.scale*120

                game_state.man.sound.setArray()
                game_state.man.sound.play(0)

                # print array
    except:
        pass  # if you dont have numeric


def _apply_gravity_and_hook_forces():
    # this should probably be moved inside update
    for player in game_state.opponents:
        player.b.yf += 22 * player.scale / 100 * game_state.master_scale

    game_state.man.yf += (
        22 * game_state.man.scale / 100 * game_state.master_scale
    )  # gravity

    game_state.man.b.yf += 22 * game_state.man.scale / 100 * game_state.master_scale

    game_state.man.clone.yf += (
        22 * game_state.man.clone.scale / 100 * game_state.master_scale
    )

    # current state, force exerted on bots, but force overridden as use absolute velocities
    for (
        player
    ) in (
        game_state.players
    ):  # used to be opponents, but now want to look out for "man"'s hook hitting bots#it will send a force now to the other opponents, but this will be ignored
        if player in game_state.grounds:
            if player.hook.weregoing == 1 and player.hook.pressingbutton3 == 1:
                if player.hook.framecount == player.maxframe:
                    for home_player in game_state.home:
                        if not home_player is player:  # so you dont hook yourself
                            if home_player.rect.collidepoint(
                                *scr_pos(player.cross.x, player.cross.y)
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


def _check_and_execute_quit():
    if game_state.going_down_for_quit:
        while data.cleanup_still_in_progress():
            pygame.event.pump()
            time.sleep(0.05)
        pygame.quit()
        sys.exit()


def _save_entity_positions():
    game_state.man.fixed.x = game_state.man.x
    game_state.man.fixed.y = game_state.man.y
    game_state.man.clone.fixed.x = game_state.man.clone.x
    game_state.man.clone.fixed.y = game_state.man.clone.y

    (
        game_state.gun_for_motion_tracking.xrectfixed,
        game_state.gun_for_motion_tracking.yrectfixed,
    ) = game_state.gun_for_motion_tracking.rect.center


def _update_game():
    _play_size_change_sound()

    # time.sleep(0.016)

    _apply_gravity_and_hook_forces()

    input_handler.handle_input(pygame.event.get())
    _check_and_execute_quit()

    _save_entity_positions()

    # lasttime = time.time()##########################################################

    for bot in game_state.bots:
        bot.preupdate()
    for sprite in game_state.sprite_list:
        # lasttime = time.time()
        # print sprite.pyname()
        sprite.update()
        # frame_lag = (time.time() - lasttime)*60
        # print frame_lag

    # frame_lag += (time.time() - lasttime)*60###############################################
    # if game_state.whilecount % 20 == 0:
    # 	print frame_lag /20
    # 	frame_lag = 0


def _draw_frame():
    if game_state.blur == 1:
        game_state.blur = 2
        _local_state.blurcount = game_state.while_count
    if game_state.blur == 2:
        if game_state.while_count - _local_state.blurcount > 150:
            game_state.blur = 0

    if game_state.needs_mask == 1:
        if game_state.blur == 2:
            _local_state.background.set_alpha(100)
            game_state.screen.blit(_local_state.background, (0, 0))
        else:
            _local_state.background.set_alpha(250)
            game_state.screen.blit(_local_state.background, (0, 0))

    for sprite in game_state.d_sprite_list:
        game_state.screen.blit(sprite.image, sprite.rect)

    pygame.display.flip()  #

    # pygame.display.set_caption(str(int(game_state.clock.get_fps())))
    # print (time.time() - lasttime)*60

    # print game_state.clock.get_fps()


def _run_game():
    game_clock = pygame.time.Clock()
    game_state.while_count = 0

    # speed checks:
    # input: 0
    # updating : 0.8
    # blitting: 0.1
    # flipping: 0.1

    while True:

        # print game_state.mpx
        # print area.width
        # print pygame.display.Info().current_w
        # print pygame.display.Info().current_h
        # area = game_state.screen.get_rect()
        game_state.while_count += 1
        # masterscale controls the map zooming in and out.#turned off when commented out, ie leave the masterscale at 1, revert to specific case
        # masterscale = 6/(man.scale/30 + 5)#this gives a combination of map changing size and player changing size
        # masterscale = 1/(man.scale/30)#this makes the man always stay the same size, and jsut hte map scales
        # print masterscale

        # data._transfer_data()
        game_clock.tick(60)

        _update_game()
        _draw_frame()


if __name__ == "__main__":
    game_state.while_count = 0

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

    _run_game()
