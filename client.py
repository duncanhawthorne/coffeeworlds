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


"""
A 2D sidescrolling shooter written in pygame
"""




game_state.listofdeaths = []


def setup_pygame():
    gametmp = "bob"

    os.environ["SDL_VIDEO_CENTERED"] = "1"  # hacky

    random.seed()
    pygame.init()
    game_state.whilecount = 0
    try:
        display = pygame.display.Info()
        game_state.resolution = (int(display.current_w), int(display.current_h))
        resolution_width, resolution_height = game_state.resolution
        scale = min(2.0 / 3.0, 1280.0 / resolution_width, 720.0 / resolution_height)
        game_state.smallresolution = (
            int(resolution_width * scale),
            int(resolution_height * scale),
        )
    except:
        print("requires pygame 1.8.1")
        sys.exit()
    game_state.screen = pygame.display.set_mode(
        game_state.smallresolution, pygame.RESIZABLE
    )
    game_state.fullscreen = 0

    os.environ.pop("SDL_VIDEO_CENTERED", None)
    # os.environ["SDL_VIDEO_CENTERED"] = "" #hacky#dont need it to be centered from now on
    # area = game_state.screen.get_rect()
    pygame.display.set_caption(gametmp)

    pygame.mouse.set_pos(
        pygame.display.get_surface().get_rect().width / 2,
        pygame.display.get_surface().get_rect().height / 2,
    )  # thanks pymike
    pygame.mouse.set_visible(0)
    # pygame.event.set_grab(1) #grab the mouse

    game_state.clock = pygame.time.Clock()


if __name__ == "__main__":
    # ----------------------------------------------------------------------------------------#

    ##main start####
    game = "coffeeworlds"

    game_state.whilecount = 0

    namecount = 0
    name = ""
    namelist = []
    SendData(
        data.client_server_sock, ["update", "nomessage"]
    )  # empty unused message just to connect
    game_state.Chat = ReceiveData(data.client_server_sock)  # get data from server
    while (namecount == 0) or (
        namecount == 1 and (name in namelist or name == "-" or name == "returnable")
    ):
        cont = True

        namelist = []
        # for i in range(0, len(game_state.Chat)):
        # 	namelist.append(game_state.Chat[i]["name"])
        for line in game_state.Chat:
            namelist.append(line)
        while cont:
            if namecount == 0:
                name = input("What is your screen name?  ")
            else:
                name = input("Sorry, name already taken. Please enter a new one: ")
            namecount = 1
            for char in name:
                if char != " ":
                    cont = False
                    break

    setup_pygame()

    # botson = raw_input("Bots on (experimental)? (y/N)  ")
    botson = "n"

    background = pygame.Surface(game_state.screen.get_size())
    background = (
        background.convert()
    )  # hack. i use convert instead of convert_alpha to let me later set whole surface alpha. damn you pygame for not letting me do this when surface has per pixel alpha
    background.fill((250, 250, 250))

    # x=0
    # y=0

    game_state.blurring = True
    game_state.blur = 0
    # if blurring:
    # 	game_state.blur = 1
    # else:
    # 	game_state.blur = 0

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

    game_state.man = Man("man.png")
    game_state.focused = game_state.man
    ultimateman = game_state.man
    game_state.man.scale = 30  # or man.scale/6
    game_state.man.name = name
    game_state.man.title = game_state.man

    bot0 = Bot("man.png")
    bot0.scale = 50
    bot0.name = name + "bot-"

    bot1 = Bot("man.png")
    bot1.scale = 50
    bot1.name = name + "bot1"

    bot2 = Bot("man.png")
    bot2.scale = 50
    bot2.name = name + "bot2"

    bot3 = Bot("man.png")
    bot3.scale = 50
    bot3.name = name + "bot3"

    game_state.home = [game_state.man]
    if botson == "y":  # ie bots turned on
        game_state.bots = [bot0]
    else:
        game_state.bots = []
    for bot in game_state.bots:
        bot.title = "bot"
        game_state.home.append(bot)

    player1 = Otherplayer("man.png")
    player2 = Otherplayer("man.png")
    player3 = Otherplayer("man.png")
    player4 = Otherplayer("man.png")
    player5 = Otherplayer("man.png")

    game_state.opponents = [player1, player2, player3, player4, player5]
    game_state.players = []
    for homer in game_state.home:
        game_state.players.append(homer)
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

    heart0 = Ground("heart.png", "heartempty.png")
    heart1 = Ground("heart.png", "heartempty.png")
    heart2 = Ground("heart.png", "heartempty.png")
    heart3 = Ground("heart.png", "heartempty.png")
    heart4 = Ground("heart.png", "heartempty.png")
    heart5 = Ground("heart.png", "heartempty.png")
    heart6 = Ground("heart.png", "heartempty.png")
    heart7 = Ground("heart.png", "heartempty.png")
    game_state.hearts = [heart0, heart1, heart2, heart3, heart4, heart5, heart6, heart7]

    cursor = Cross("cross.png")
    cursor.title = "cursor"
    cursor.parent = game_state.man

    ##start

    game_state.dspritelist = [game_state.front]
    for heart in game_state.hearts:
        game_state.dspritelist.append(heart)

    game_state.dspritelist += [game_state.man.flag, game_state.man.hook]
    for i in range(len(game_state.man.gunlist)):
        if i != 4:  # remove the clone
            for item in game_state.man.gunlist[i][1]:
                game_state.dspritelist.append(item)  # ie the bullets
    game_state.dspritelist += [game_state.man.gunlist[0][0]]
    game_state.dspritelist += [game_state.man]

    for bot in game_state.bots:
        game_state.dspritelist += [bot.flag]
        for i in range(len(bot.gunlist)):
            if i != 4:  # removes the clone#hack
                for item in bot.gunlist[i][1]:
                    game_state.dspritelist.append(item)  # ie the bullets
        game_state.dspritelist += [bot.gunlist[0][0]]
        game_state.dspritelist += [bot]

    game_state.dspritelist.append(cursor)

    ###end

    ####start

    game_state.spritelist = [game_state.back]
    game_state.spritelist.append(game_state.gunformotiontracking)

    game_state.spritelist += [game_state.man, game_state.man.flag]
    game_state.spritelist += [game_state.man.hook, game_state.man.cross]

    for item in game_state.man.gunlist:
        game_state.spritelist.append(item[0])  # ie the guns

    for i in range(len(game_state.man.gunlist)):
        for item in game_state.man.gunlist[i][1]:
            game_state.spritelist.append(item)  # ie the bullets

    for bot in game_state.bots:
        game_state.spritelist += [bot, bot.flag]

    for bot in game_state.bots:
        for item in bot.gunlist:
            game_state.spritelist.append(item[0])  # ie the guns

        for i in range(len(bot.gunlist)):
            for item in bot.gunlist[i][1]:
                game_state.spritelist.append(item)  # ie the bullets

    game_state.spritelist.append(game_state.front)
    for heart in game_state.hearts:
        game_state.spritelist.append(heart)

    game_state.spritelist.append(cursor)

    ###end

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

    for heartpiece in game_state.hearts:
        heartpiece.x, heartpiece.y = findempty(game_state.front)

    for player in game_state.home:
        # join the server
        SendData(
            data.client_server_sock, ["update", "+", {"name": player.name}]
        )  # empty data to turn it into a tuple, should be able to use a *
        ReceiveData(data.client_server_sock)

        SendData(data.client_server_sock, ["update", None])
        ReceiveData(data.client_server_sock)

    for player in game_state.home:
        SendData(
            data.client_server_sock,
            [
                "update",
                "Fsetstart",
                {"name": player.name, "init": [player.init.x, player.init.y]},
            ],
        )
        ReceiveData(data.client_server_sock)

    game_state.whilecount = 0  # need this!
    data.transferdata()  # one head start of data transfer, probably not necessary
    six.moves._thread.start_new_thread(data.masstransfer, ())  # type: ignore[protected-member]

    # focused = clone

    # print man.rect

    lag = 0
    gameclock = pygame.time.Clock()
    game_state.whilecount = 0
    while 1:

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
        gameclock.tick(60)

        try:
            if game_state.whilecount % 2 == 0:  # and 1 == 2:
                if game_state.man.modifiedscale == 1:
                    game_state.man.sound.stop()
                    for i in range(len(game_state.man.sound.array)):
                        # print i
                        # print array[i]
                        game_state.man.sound.array[i][0] = int(
                            4000
                            * math.sin(
                                i / 220 * 2 * math.pi / game_state.man.scale * 240
                            )
                        )
                        game_state.man.sound.array[i][1] = game_state.man.sound.array[
                            i
                        ][0]
                    # print 1/220*2*math.pi/man.scale*120

                    game_state.man.sound.setArray()
                    game_state.man.sound.play(0)

                    # print array
        except:
            pass  # if you dont have numeric

        # time.sleep(0.016)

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
                        for homer in game_state.home:
                            if not homer is player:  # so you dont hook yourself
                                if homer.rect.collidepoint(
                                    *scrpos(player.cross.x, player.cross.y)
                                ):
                                    # print "initiate force"
                                    player.hook.distance = distance(
                                        player.cross, player
                                    )
                                    homer.yf -= (
                                        0.4
                                        * player.hook.distance
                                        * math.cos(player.hook.angle)
                                        * (player.scale / 100)
                                        / (homer.scale / 100)
                                    )
                                    homer.xf -= (
                                        0.4
                                        * player.hook.distance
                                        * math.sin(player.hook.angle)
                                        * (player.scale / 100)
                                        / (homer.scale / 100)
                                    )

        readinput.readinput(pygame.event.get())
        if game_state.goingdownforquit:
            while not game_state.cleanupcomplete:
                pygame.event.pump()
                time.sleep(0.05)
            pygame.quit()
            sys.exit()

        game_state.man.fixed.x = game_state.man.x
        game_state.man.fixed.y = game_state.man.y
        game_state.man.clone.fixed.x = game_state.man.clone.x
        game_state.man.clone.fixed.y = game_state.man.clone.y

        (
            game_state.gunformotiontracking.xrectfixed,
            game_state.gunformotiontracking.yrectfixed,
        ) = game_state.gunformotiontracking.rect.center

        # lasttime = time.time()##########################################################

        for bot in game_state.bots:
            bot.preupdate()
        for sprite in game_state.spritelist:
            # lasttime = time.time()
            # print sprite.pyname()
            sprite.update()
            # lag = (time.time() - lasttime)*60
            # print lag

        # lag += (time.time() - lasttime)*60###############################################
        # if game_state.whilecount % 20 == 0:
        # 	print lag /20
        # 	lag = 0

        if game_state.blur == 1:
            game_state.blur = 2
            game_state.blurcount = game_state.whilecount
        if game_state.blur == 2:
            if game_state.whilecount - game_state.blurcount > 150:
                game_state.blur = 0

        if game_state.needsmask == 1:
            if game_state.blur == 2:
                background.set_alpha(100)
                game_state.screen.blit(background, (0, 0))
            else:
                background.set_alpha(250)
                game_state.screen.blit(background, (0, 0))

        swidth = pygame.display.get_surface().get_rect().width
        sheight = pygame.display.get_surface().get_rect().height
        for sprite in game_state.dspritelist:
            # game_state.screen.blit(sprite.image, (0,0, swidth,sheight), (-sprite.rect.left,-sprite.rect.top,swidth,sheight))#only blits what is on the game_state.screen (is this necessary?)#shouldnt think so. ...so use old method
            game_state.screen.blit(sprite.image, sprite.rect)

        pygame.display.flip()  #

        # pygame.display.set_caption(str(int(game_state.clock.get_fps())))
        # print (time.time() - lasttime)*60

        # print game_state.clock.get_fps()

    # speed checks:
    # input: 0
    # updating : 0.8
    # blitting: 0.1
    # flipping: 0.1
