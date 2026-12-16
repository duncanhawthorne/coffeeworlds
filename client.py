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
from gun import Gun
import data


"""
A 2D sidescrolling shooter written in pygame
"""


def readinput(events):
    man = game_state.focused
    game_state.hitter = man
    game_state.mpx, game_state.mpy = pygame.mouse.get_pos()
    if man.scale < 5:  # provides minimum scaling
        man.scaleincrement = 0
    for event in events:
        if event.type == pygame.VIDEORESIZE:
            game_state.smallresolution = event.size
            game_state.screen = pygame.display.set_mode(
                game_state.smallresolution, pygame.RESIZABLE
            )  # event.size gives the size of the resized window as a rect
        if (
            event.type == QUIT
            or (event.type == KEYDOWN and event.key == K_q)
            or (event.type == KEYDOWN and event.key == K_ESCAPE)
        ):
            game_state.goingdownforquit = 1
            return
        if event.type == KEYDOWN:
            if event.key == K_f:
                if game_state.fullscreen == 0:
                    game_state.fullscreen = 1
                    pygame.event.set_grab(1)
                    game_state.screen = pygame.display.set_mode(
                        game_state.resolution, pygame.FULLSCREEN
                    )
                else:
                    game_state.fullscreen = 0
                    pygame.event.set_grab(0)
                    game_state.screen = pygame.display.set_mode(
                        game_state.smallresolution, pygame.RESIZABLE
                    )
            if event.key == K_r:  # reset key
                for flag in man.flagbag:
                    # print "flag dropped"
                    man.flagbag.remove(flag)
                    SendData(
                        data.client_server_sock,
                        ["update", "FR", {"name": flag.parent.name}],
                    )
                    trash = ReceiveData(data.client_server_sock)
                gotlife.play(0)
                man.x = man.init.x
                man.y = man.init.y
                man.xv = 0
                man.modifiedx = 1
                man.modifiedy = 1
                man.b.modifiedx = 1
                man.b.modifiedy = 1

                for itemtmp in man.gunlist[0][1]:
                    itemtmp.hashit = 1

                man.gun1.b.hashit = 1

                man.yv = 0
                man.scale = 30
                man.hashitr = 0
                man.hashitl = 0
                man.hashitb = 0
                man.hashitt = 0
                game_state.pressingbutton3 = 0
                man.hook.pressingbutton3 = 0
                man.jumpcount = 0

                if game_state.blurring:
                    game_state.blur = 1
            if event.key == K_w:
                man.scaleincrement = +5
                man.modifiedscale = 1
            elif event.key == K_s:
                if man.scale > 5:
                    man.scaleincrement = -5
                man.modifiedscale = 1
            elif event.key == K_a:
                game_state.pressinga = 1
            elif event.key == K_d:
                game_state.pressingd = 1
            elif event.key == K_SPACE:
                if man.jumpcount == 0 or man.jumpcount == 1:
                    jump.play(0)
                    man.modifiedy = 1
                    if man.yvc >= 0:  # ie going down#to allow double jumping
                        man.yv = -220 * (man.scale / 100) * game_state.masterscale

                    else:
                        man.yv += -220 * (man.scale / 100) * game_state.masterscale

                    man.jumpcount += 1
        elif event.type == MOUSEBUTTONDOWN:
            if event.button == 4:
                if man is ultimateman:
                    changegun.play(0)
                    man.scroll += 1
                    man.gun = man.gunlist[man.scroll % len(man.gunlist)][0]
                    man.b = man.gunlist[man.scroll % len(man.gunlist)][1][0]
                    game_state.dspritelist[
                        game_state.dspritelist.index(
                            man.gunlist[(man.scroll - 1) % len(man.gunlist)][0]
                        )
                    ] = man.gunlist[man.scroll % len(man.gunlist)][0]
            if event.button == 5:
                if man is ultimateman:
                    changegun.play(0)
                    man.scroll -= 1
                    man.gun = man.gunlist[man.scroll % len(man.gunlist)][0]
                    man.b = man.gunlist[man.scroll % len(man.gunlist)][1][0]
                    game_state.dspritelist[
                        game_state.dspritelist.index(
                            man.gunlist[(man.scroll + 1) % len(man.gunlist)][0]
                        )
                    ] = man.gunlist[man.scroll % len(man.gunlist)][0]
            if event.button == 1:

                if (
                    game_state.focused == ultimateman.clone
                ):  # needs to above where it is set to be man.clone
                    cursor.parent = ultimateman
                    cursor.scalel = 0  # hack to make colors update
                    explode.play(0)
                    ultimateman.clone.scaleincrement = 0
                    ultimateman.clone.state = 0

                    ultimateman.clone.hook.weregoing = 0
                    ultimateman.clone.hook.pressingbutton3 = 0
                    for playertmp in game_state.opponents + game_state.home:
                        if (
                            distance(playertmp, ultimateman.clone) <= 80
                        ):  # so no advantage to scaling
                            if (
                                not [playertmp, ultimateman] in game_state.listofdeaths
                            ):  # only add new deaths.
                                game_state.listofdeaths.append([playertmp, ultimateman])
                    game_state.dspritelist.remove(ultimateman.clone)
                    game_state.dspritelist.remove(ultimateman.clone.hook)
                    game_state.focused = ultimateman
                    game_state.gunformotiontracking.parent = game_state.focused

                if man is ultimateman:
                    if man.scroll % len(man.gunlist) == 0:
                        for itemtmp in man.gunlist[0][1]:
                            man.b = itemtmp
                            if man.b.hashit == 1:  # make sure in sync

                                man.b.explodecount = 0
                                man.b.explosive = 0
                                pistolfire.play(0)
                                man.b.hashit = 0
                                man.b.angle = man.gun.angle
                                man.b.x = int(man.x)
                                man.b.y = int(man.y)
                                man.b.xv = (
                                    int(
                                        500
                                        * -math.sin(man.gun.angle)
                                        * (man.scale / 100)
                                    )
                                    * game_state.masterscale
                                    + man.xvlast
                                )

                                man.b.yv = (
                                    int(
                                        500
                                        * -math.cos(man.gun.angle)
                                        * (man.scale / 100)
                                    )
                                    * game_state.masterscale
                                    + man.yvlast
                                )

                                man.b.modifiedx = 1
                                man.b.modifiedy = 1
                                break

                    if man.scroll % len(man.gunlist) == 1:
                        if man.b.hashit == 1:  # make sure in sync
                            man.b.explodecount = 0
                            man.b.explosive = 1
                            fire.play(0)
                            man.b.hashit = 0
                            man.b.angle = man.gun.angle
                            man.b.x = int(man.x)
                            man.b.y = int(man.y)
                            man.b.xv = (
                                int(200 * -math.sin(man.gun.angle) * (man.scale / 100))
                                * game_state.masterscale
                                + man.xvlast
                            )

                            man.b.yv = (
                                int(200 * -math.cos(man.gun.angle) * (man.scale / 100))
                                * game_state.masterscale
                                + man.yvlast
                            )

                            man.b.modifiedx = 1
                            man.b.modifiedy = 1
                    if man.scroll % len(man.gunlist) == 2:
                        man.gunlist[2][0].laser0.on = 1
                    if man.scroll % len(man.gunlist) == 3:
                        man.gunlist[3][0].flame.on = 1

                    if man.scroll % len(man.gunlist) == 4:
                        clone.play(0)
                        cursor.parent = ultimateman.clone
                        cursor.scalel = 0  # hack to make colors update
                        game_state.dspritelist.append(man.clone)
                        game_state.dspritelist.append(man.clone.hook)
                        man.clone.x, man.clone.y = man.x, man.y
                        man.clone.scale = man.scale
                        man.clone.xv = 0
                        man.clone.yv = 0
                        man.clone.modifiedx = 1
                        man.clone.modifiedy = 1
                        man.clone.state = 1
                        man.hook.weregoing = 0
                        man.hook.pressingbutton3 = 0
                        man.scaleincrement = 0
                        game_state.gunformotiontracking.parent = man.clone
                        game_state.focused = man.clone
            if event.button == 3:
                game_state.pressingbutton3 = 1
                man.hook.pressingbutton3 = 1
        elif event.type == KEYUP:
            if event.key == K_w:
                man.scaleincrement = 0
                man.modifiedscale = 0
            elif event.key == K_s:
                man.scaleincrement = 0
                man.modifiedscale = 0
            elif event.key == K_a:
                game_state.pressinga = 0
            elif event.key == K_d:
                None
                game_state.pressingd = 0
        elif event.type == MOUSEBUTTONUP:
            if event.button == 3:
                game_state.pressingbutton3 = 0
                man.hook.pressingbutton3 = 0

            if event.button == 1:
                if game_state.focused is ultimateman:
                    game_state.focused.gunlist[3][
                        0
                    ].flame.on = 0  # cant just check man, but man only gets updated at top of this routine
    if game_state.pressingbutton3 == 1:
        if game_state.tmpcount == 0:  # set it up, one time only, but on every click
            tmpangle = findangle(
                man.x, man.y, *realpos(game_state.mpx, game_state.mpy)
            )  # *to turn into tuple
            for itmp in range(0, int(70 * man.scale / 32 * game_state.masterscale)):

                hookfire.play(0)
                if isblack(
                    *scrpos(
                        man.x + math.sin(tmpangle) * itmp * 5,
                        man.y + math.cos(tmpangle) * itmp * 5,
                    )
                ):
                    man.hook.weregoing = 1

                    (man.cross.x, man.cross.y) = (
                        man.x + math.sin(tmpangle) * itmp * 5,
                        man.y + math.cos(tmpangle) * itmp * 5,
                    )
                    man.cross.hookedobject = (
                        game_state.isblackobject
                    )  # this is useful is the object moves, so the hook can stay stuck to the relative part
                    man.cross.relativex = man.cross.x - game_state.isblackobject.x
                    man.cross.relativey = man.cross.y - game_state.isblackobject.y
                    (man.cross.x, man.cross.y) = (
                        man.cross.relativex + man.cross.hookedobject.x,
                        man.cross.relativey + man.cross.hookedobject.y,
                    )
                    break
                else:
                    man.hook.weregoing = 0
                    (man.cross.x, man.cross.y) = (
                        man.x + math.sin(tmpangle) * itmp * 5,
                        man.y + math.cos(tmpangle) * itmp * 5,
                    )

            game_state.tmpcount = 1  # so we dont redo the setup
        if (
            man.hook.weregoing == 1 and man.hook.framecount == man.maxframe
        ):  # check this every click, every fraction of hold, but only act on good clikcs
            (man.cross.x, man.cross.y) = (
                man.cross.relativex + man.cross.hookedobject.x,
                man.cross.relativey + man.cross.hookedobject.y,
            )  # in case hookedobject has moved
            man.hook.distance = distance(man, man.cross)
            man.yf += (
                0.4
                * man.hook.distance
                * math.cos(man.hook.angle)
                * (man.scale / 100)
                * game_state.masterscale
            )  # not perfect, should be hookdistance-man.width. ie hook from closest side of man, not from center

            man.xf += (
                0.4
                * man.hook.distance
                * math.sin(man.hook.angle)
                * (man.scale / 100)
                * game_state.masterscale
            )

    else:  # ie stopped pressing button3
        hookfire.stop()
        game_state.tmpcount = 0  # so allow to go back into the setup
        man.hook.framecount = 1
    if game_state.pressinga == 1:
        if man.xvc >= 0:  # moving right
            man.xf += -200 * (man.scale / 100) * game_state.masterscale

        else:  # moving left
            if man.xvc >= -10.0 * (man.scale / 100) * game_state.masterscale:

                man.xf += -200 * (man.scale / 100) * game_state.masterscale

            else:  # maximum speed
                man.xf += -20 * (man.scale / 100) * game_state.masterscale

    if game_state.pressingd == 1:
        if man.xvc <= 0:  # moving left
            man.xf += 200 * (man.scale / 100) * game_state.masterscale

        else:  # moving right
            if man.xvc <= 10.0 * (man.scale / 100) * game_state.masterscale:

                man.xf += 200 * (man.scale / 100) * game_state.masterscale

            else:
                man.xf += 20 * (man.scale / 100) * game_state.masterscale


game_state.listofdeaths = []


def setup_pygame():
    gametmp = "bob"
    None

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
            None  # if you dont have numeric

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

        readinput(pygame.event.get())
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
