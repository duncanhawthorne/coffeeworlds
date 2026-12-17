from __future__ import division, absolute_import, print_function

import colorsys
import math
import os
import pygame
import random
import select
import socket
import sys
import time
from pygame.locals import *
from six.moves import input
from six.moves import range
from Net import *
import six

sys.path.append(os.path.split(sys.path[0])[0])

if not pygame.font:
    print("Warning, fonts disabled")

from utils import *
from man import Man
from ground import Ground
from other_player import Otherplayer
from cross import Cross
from bot import Bot
from sound import *
import readinput
from gun import Gun
import data
import setup_pygame


"""
A 2D sidescrolling shooter written in pygame
"""


def setup_background():
    game_state.background = pygame.Surface(game_state.screen.get_size())
    game_state.background = (
        game_state.background.convert()
    )  # hack. i use convert instead of convert_alpha to let me later set whole surface alpha. damn you pygame for not letting me do this when surface has per pixel alpha
    game_state.background.fill((250, 250, 250))

    # x=0
    # y=0

    game_state.blurring = True
    game_state.blur = 0
    # if blurring:
    # 	game_state.blur = 1
    # else:
    # 	game_state.blur = 0


def setup_map():
    # set the map here
    game_state.scene = "3"
    if game_state.scene == "2":  # hack for ease
        game_state.needsmask = 1  # unless we are doing blurring, may as well leave as 1, but really depennds on whether front background is transparent, or a pattern. transparent needs mask
    else:
        game_state.needsmask = 0  # hack
    game_state.front = Ground("map" + game_state.scene + "front.png")
    game_state.back = Ground("map" + game_state.scene + "back.png")

    # front.blur = 1

    game_state.front.back = game_state.back
    game_state.back.front = game_state.front

    game_state.back.scale = 4800  # remember to change the scale above, for bodge test
    game_state.front.scale = game_state.back.scale
    # these are 4800,6400 for map1,map2


def setup_players():
    game_state.man = Man("man.png")
    game_state.focused = game_state.man
    game_state.man.scale = 30  # or man.scale/6
    game_state.man.name = data.name
    game_state.man.title = game_state.man

    first_bot = Bot("man.png")
    first_bot.scale = 50
    first_bot.name = data.name + "bot-"

    second_bot = Bot("man.png")
    second_bot.scale = 50
    second_bot.name = data.name + "bot1"

    third_bot = Bot("man.png")
    third_bot.scale = 50
    third_bot.name = data.name + "bot2"

    fourth_bot = Bot("man.png")
    fourth_bot.scale = 50
    fourth_bot.name = data.name + "bot3"

    game_state.home = [game_state.man]

    # bots_enabled = raw_input("Bots on (experimental)? (y/N)  ")
    bots_enabled = "n"
    if bots_enabled == "y":  # ie bots turned on
        game_state.bots = [first_bot]
    else:
        game_state.bots = []
    for bot in game_state.bots:
        bot.title = "bot"
        game_state.home.append(bot)

    first_opponent = Otherplayer("man.png")
    second_opponent = Otherplayer("man.png")
    third_opponent = Otherplayer("man.png")
    fourth_opponent = Otherplayer("man.png")
    fifth_opponent = Otherplayer("man.png")

    game_state.opponents = [
        first_opponent,
        second_opponent,
        third_opponent,
        fourth_opponent,
        fifth_opponent,
    ]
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


def setup_world_objects():
    game_state.grounds = [
        game_state.back,
        game_state.man,
    ]  # had bot in, but now he is on the network so doesnt need to be on grounds
    for bot in game_state.bots:
        game_state.grounds.append(bot)
    for ground in game_state.grounds:
        ground.array = pygame.surfarray.array2d(ground.image)

    game_state.gunformotiontracking = Gun(
        "blank.png"
    )  # hack # there is inherent circularity in the way we choose the screen center, based on the mouse position, which can only be found relative to other objects by knowing the screen center. therefore we make a dummy image (hopefully drawn at the bottom) to resolve this, by being able to reference something else
    game_state.gunformotiontracking.parent = game_state.man
    game_state.gunformotiontracking.gunnumber = 0
    # gunformotiontracking.original2, gunformotiontracking.rect2 = load_image("blank.png", None)#dont need this as not rendered

    first_heart = Ground("heart.png", "heartempty.png")
    second_heart = Ground("heart.png", "heartempty.png")
    third_heart = Ground("heart.png", "heartempty.png")
    fourth_heart = Ground("heart.png", "heartempty.png")
    fifth_heart = Ground("heart.png", "heartempty.png")
    sixth_heart = Ground("heart.png", "heartempty.png")
    seventh_heart = Ground("heart.png", "heartempty.png")
    eighth_heart = Ground("heart.png", "heartempty.png")
    game_state.hearts = [
        first_heart,
        second_heart,
        third_heart,
        fourth_heart,
        fifth_heart,
        sixth_heart,
        seventh_heart,
        eighth_heart,
    ]

    game_state.cursor = Cross("cross.png")
    game_state.cursor.title = "cursor"
    game_state.cursor.parent = game_state.man


def setup_draw_list():
    ##start

    game_state.dspritelist = [game_state.front]
    for heart in game_state.hearts:
        game_state.dspritelist.append(heart)

    game_state.dspritelist += [game_state.man.flag, game_state.man.hook]
    for gun_index in range(len(game_state.man.gunlist)):
        if gun_index != 4:  # remove the clone
            for item in game_state.man.gunlist[gun_index][1]:
                game_state.dspritelist.append(item)  # ie the bullets
    game_state.dspritelist += [game_state.man.gunlist[0][0]]
    game_state.dspritelist += [game_state.man]

    for bot in game_state.bots:
        game_state.dspritelist += [bot.flag]
        for gun_index in range(len(bot.gunlist)):
            if gun_index != 4:  # removes the clone#hack
                for item in bot.gunlist[gun_index][1]:
                    game_state.dspritelist.append(item)  # ie the bullets
        game_state.dspritelist += [bot.gunlist[0][0]]
        game_state.dspritelist += [bot]

    game_state.dspritelist.append(game_state.cursor)

    ###end


def setup_update_list():
    ####start

    game_state.spritelist = [game_state.back]
    game_state.spritelist.append(game_state.gunformotiontracking)

    game_state.spritelist += [game_state.man, game_state.man.flag]
    game_state.spritelist += [game_state.man.hook, game_state.man.cross]

    for item in game_state.man.gunlist:
        game_state.spritelist.append(item[0])  # ie the guns

    for gun_index in range(len(game_state.man.gunlist)):
        for item in game_state.man.gunlist[gun_index][1]:
            game_state.spritelist.append(item)  # ie the bullets

    for bot in game_state.bots:
        game_state.spritelist += [bot, bot.flag]

    for bot in game_state.bots:
        for item in bot.gunlist:
            game_state.spritelist.append(item[0])  # ie the guns

        for gun_index in range(len(bot.gunlist)):
            for item in bot.gunlist[gun_index][1]:
                game_state.spritelist.append(item)  # ie the bullets

    game_state.spritelist.append(game_state.front)
    for heart in game_state.hearts:
        game_state.spritelist.append(heart)

    game_state.spritelist.append(game_state.cursor)

    ###end


def spawn_entities():
    # this needs to be done first to allow the findempty test to come up with REAL empty places
    #########hack
    game_state.man.fixed.x = game_state.man.x
    game_state.man.fixed.y = game_state.man.y
    (
        game_state.gunformotiontracking.xrectfixed,
        game_state.gunformotiontracking.yrectfixed,
    ) = game_state.gunformotiontracking.rect.center

    game_state.mpx, game_state.mpy = pygame.mouse.get_pos()
    game_state.man.init.x, game_state.man.init.y = findempty(game_state.front)
    game_state.man.x = game_state.man.init.x
    game_state.man.y = game_state.man.init.y

    game_state.man.fixed.x = game_state.man.x
    game_state.man.fixed.y = game_state.man.y
    (
        game_state.gunformotiontracking.xrectfixed,
        game_state.gunformotiontracking.yrectfixed,
    ) = game_state.gunformotiontracking.rect.center

    for sprite in game_state.spritelist:
        sprite.update()
    for sprite in game_state.spritelist:
        sprite.update()
    ########end of hack

    for item in game_state.home:
        item.init.x, item.init.y = findempty(game_state.front)
        item.x = item.init.x
        item.y = item.init.y

    for heart_piece in game_state.hearts:
        heart_piece.x, heart_piece.y = findempty(game_state.front)


def play_size_change_sound():
    try:
        if game_state.whilecount % 2 == 0:  # and 1 == 2:
            if game_state.man.modifiedscale == 1:
                game_state.man.sound.stop()
                for sound_index in range(len(game_state.man.sound.array)):
                    # print sound_index
                    # print array[sound_index]
                    game_state.man.sound.array[sound_index][0] = int(
                        4000
                        * math.sin(
                            sound_index
                            / 220
                            * 2
                            * math.pi
                            / game_state.man.scale
                            * 240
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


def apply_gravity_and_hook_forces():
    # this should probably be moved inside update
    for player in game_state.opponents:
        player.b.yf += 22 * player.scale / 100 * game_state.masterscale

    game_state.man.yf += (
        22 * game_state.man.scale / 100 * game_state.masterscale
    )  # gravity

    game_state.man.b.yf += 22 * game_state.man.scale / 100 * game_state.masterscale

    game_state.man.clone.yf += (
        22 * game_state.man.clone.scale / 100 * game_state.masterscale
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
                                *scrpos(player.cross.x, player.cross.y)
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


def check_and_execute_quit():
    if game_state.goingdownforquit:
        while data.cleanupstillinprogress():
            pygame.event.pump()
            time.sleep(0.05)
        pygame.quit()
        sys.exit()


def save_entity_positions():
    game_state.man.fixed.x = game_state.man.x
    game_state.man.fixed.y = game_state.man.y
    game_state.man.clone.fixed.x = game_state.man.clone.x
    game_state.man.clone.fixed.y = game_state.man.clone.y

    (
        game_state.gunformotiontracking.xrectfixed,
        game_state.gunformotiontracking.yrectfixed,
    ) = game_state.gunformotiontracking.rect.center


def update_game():
    play_size_change_sound()

    # time.sleep(0.016)

    apply_gravity_and_hook_forces()

    readinput.readinput(pygame.event.get())
    check_and_execute_quit()

    save_entity_positions()

    # lasttime = time.time()##########################################################

    for bot in game_state.bots:
        bot.preupdate()
    for sprite in game_state.spritelist:
        # lasttime = time.time()
        # print sprite.pyname()
        sprite.update()
        # frame_lag = (time.time() - lasttime)*60
        # print frame_lag

    # frame_lag += (time.time() - lasttime)*60###############################################
    # if game_state.whilecount % 20 == 0:
    # 	print frame_lag /20
    # 	frame_lag = 0


def draw_frame():
    if game_state.blur == 1:
        game_state.blur = 2
        game_state.blurcount = game_state.whilecount
    if game_state.blur == 2:
        if game_state.whilecount - game_state.blurcount > 150:
            game_state.blur = 0

    if game_state.needsmask == 1:
        if game_state.blur == 2:
            game_state.background.set_alpha(100)
            game_state.screen.blit(game_state.background, (0, 0))
        else:
            game_state.background.set_alpha(250)
            game_state.screen.blit(game_state.background, (0, 0))

    for sprite in game_state.dspritelist:
        game_state.screen.blit(sprite.image, sprite.rect)

    pygame.display.flip()  #

    # pygame.display.set_caption(str(int(game_state.clock.get_fps())))
    # print (time.time() - lasttime)*60

    # print game_state.clock.get_fps()


def run_game():
    game_clock = pygame.time.Clock()
    game_state.whilecount = 0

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
        game_state.whilecount += 1
        # masterscale controls the map zooming in and out.#turned off when commented out, ie leave the masterscale at 1, revert to specific case
        # masterscale = 6/(man.scale/30 + 5)#this gives a combination of map changing size and player changing size
        # masterscale = 1/(man.scale/30)#this makes the man always stay the same size, and jsut hte map scales
        # print masterscale

        # transferdata()
        game_clock.tick(60)

        update_game()
        draw_frame()


if __name__ == "__main__":
    game_state.whilecount = 0

    setup_pygame.setup_pygame()

    setup_background()

    setup_map()

    setup_players()

    setup_world_objects()

    setup_draw_list()

    setup_update_list()

    spawn_entities()

    data.initialandongoingtransfer()  # get initial data from server, including other players

    # focused = clone

    # print man.rect

    run_game()