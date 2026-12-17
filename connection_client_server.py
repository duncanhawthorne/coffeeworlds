from __future__ import division, absolute_import, print_function

import math
import random

import pygame
import six
from six.moves import input
from six.moves import range

import game_state
from Net import receive_data, send_data, socket
from sound import fire, gotlife, hookfire, injure
from utils import distance, order


class _LocalState:
    def __init__(self):
        self.scoreaverage = 0
        self.scores = [0]
        self.Chat = []


_local_state = _LocalState()


def _connect():
    client_server_sock_tmp = socket.socket()
    try:
        client_server_sock_tmp.connect(("localhost", 6317))
    except OSError:
        client_server_sock_tmp.close()
        raise
    return client_server_sock_tmp


def _deal_with_data():
    botcontinue = 0
    game_state.number_of_players = len(_local_state.Chat)

    scoretotal = 0
    for c in _local_state.Chat:
        scoretotal += _local_state.Chat[c]["score"]
    _local_state.scoreaverage = scoretotal / game_state.number_of_players

    _local_state.scores = []
    for c in _local_state.Chat:
        _local_state.scores.append(_local_state.Chat[c]["score"])

    for c in _local_state.Chat:
        for item in game_state.home:  # fixme rename the bot2
            if botcontinue == 0:
                if c == item.name:  # stuff for me
                    botcontinue = 1
                    # if c[8][1] == "r":
                    # 	send_data(client_server_sock,["update","FR",(name, "empty"), (man.init.x, man.init.y)])

                    flagowner = 0
                    for opponent2 in (
                        game_state.opponents + game_state.bots + [game_state.man]
                    ):
                        if not opponent2 is item:  # not checking itself#unecessary
                            if opponent2.name == _local_state.Chat[c]["flag"]["owner"]:
                                item.flag.holder = opponent2
                                flagowner = 1
                                item.flag.flagtaken = 1
                    if flagowner == 0:
                        item.flag.holder = 0
                        item.flag.x = _local_state.Chat[c]["flag"]["current"][0]
                        item.flag.y = _local_state.Chat[c]["flag"]["current"][1]
                        item.flag.flagtaken = 0

                    if _local_state.Chat[c]["health"] < item.lasthealth:
                        item.scalel = 0  # little hack to make colors update
                        injure.play(0)

                        if game_state.blurring:
                            if item is game_state.man:
                                # front.blur = 1
                                game_state.blur = 1

                    item.lasthealth = _local_state.Chat[c]["health"]

                    item.score = _local_state.Chat[c]["score"]
                    item.position = order(item.score, _local_state.scores)

                    if _local_state.Chat[c]["health"] == 0:  # ie dead
                        if item is game_state.man:
                            game_state.blur = 0  # hacky
                        item.targetfound = 0
                        # print "resetting position"

                        for flag in item.flagbag:
                            item.flagbag.remove(flag)
                            send_data(
                                client_server_sock,
                                [
                                    "update",
                                    "FD",
                                    {
                                        "name": flag.parent.name,
                                        "where": [item.x, item.y],
                                    },
                                ],
                            )
                            receive_data(client_server_sock)
                        # flag.flagtaken = 0
                        # flag.holder = None
                        item.x = item.init.x
                        item.y = item.init.y
                        item.xv = 0
                        item.yv = 0
                        item.modifiedx = 1
                        item.modifiedy = 1
                        item.xf = 0
                        item.yf = 0
                        item.hook.weregoing = 0
                        item.scale = 30
                        item.b.hashit = 1

                        item.scalel = 0
                        item.rcolorl = 0  # little hack to make colors update

                        send_data(
                            client_server_sock, ["update", "*", {"name": item.name}]
                        )
                        receive_data(client_server_sock)
                        gotlife.play(distance(game_state.man, item))

        if botcontinue == 1:
            botcontinue = 0
            continue  # uncomment this will turn off seeing network image of bots#not redundant

        for opponent in game_state.opponents:
            if opponent.name == c:
                opponent.scroll = _local_state.Chat[c]["gun"]
                if opponent.scroll != opponent.lastscroll:
                    opponent.gun = opponent.gunlist[
                        opponent.scroll % len(opponent.gunlist)
                    ][0]
                    opponent.b = opponent.gunlist[
                        opponent.scroll % len(opponent.gunlist)
                    ][1][0]
                    game_state.d_sprite_list[
                        game_state.d_sprite_list.index(
                            opponent.gunlist[
                                opponent.lastscroll % len(opponent.gunlist)
                            ][0]
                        )
                    ] = opponent.gunlist[opponent.scroll % len(opponent.gunlist)][0]
                opponent.lastscroll = opponent.scroll

                flagowner = 0
                for opponent2 in game_state.opponents:  # and man?
                    if opponent2.name == _local_state.Chat[c]["flag"]["owner"]:
                        opponent.flag.holder = opponent2
                        opponent.flag.flagtaken = 1
                        flagowner = 1

                if flagowner == 0:
                    if game_state.man.name == _local_state.Chat[c]["flag"]["owner"]:
                        opponent.flag.holder = game_state.man
                        opponent.flag.flagtaken = 1
                        flagowner = 1

                if flagowner == 0:
                    opponent.flag.holder = 0
                    opponent.flag.x = _local_state.Chat[c]["flag"]["current"][0]
                    opponent.flag.y = _local_state.Chat[c]["flag"]["current"][1]
                    opponent.flag.flagtaken = 0

                opponent.score = _local_state.Chat[c]["score"]
                opponent.position = order(opponent.score, _local_state.scores)
                if _local_state.Chat[c]["health"] < opponent.lasthealth:
                    injure.play(distance(game_state.man, opponent))

                if _local_state.Chat[c]["health"] > opponent.lasthealth:
                    gotlife.play(distance(game_state.man, opponent))

                opponent.lasthealth = _local_state.Chat[c]["health"]

                opponent.scale = _local_state.Chat[c]["scale"]
                try:
                    if opponent.scale != opponent.lastscale:
                        if game_state.while_count % 2 == 0:  # and 1 == 2:
                            opponent.sound.stop()  # probably should have the sound belonging to the opponent
                            for i in range(len(opponent.sound.array)):
                                # print i
                                # print array[i]
                                opponent.sound.array[i][0] = int(
                                    4000
                                    * math.sin(
                                        i / 220 * 2 * math.pi / opponent.scale * 240
                                    )
                                )
                                opponent.sound.array[i][1] = opponent.sound.array[i][0]
                            # print 1/220*2*math.pi/man.scale*120

                            opponent.sound.setArray()
                            opponent.sound.play(distance(opponent, game_state.man))
                except:
                    pass
                opponent.lastscale = opponent.scale

                opponent.xv = _local_state.Chat[c]["velocity"]["man"][0]
                opponent.yv = _local_state.Chat[c]["velocity"]["man"][1]

                opponent.x = _local_state.Chat[c]["position"]["man"][0]
                opponent.y = _local_state.Chat[c]["position"]["man"][1]

                opponent.timesinceupdate = 0

                if _local_state.Chat[c]["clonestate"] == 0:
                    if (
                        _local_state.Chat[c]["velocity"]["bullet"][0] != 0
                        or _local_state.Chat[c]["velocity"]["bullet"][1] != 0
                    ) and opponent.b.hashit == 1:  # send out bullet
                        fire.play(distance(game_state.man, opponent))

                        if opponent.b.hashit == 1:
                            opponent.b.hashit = 0
                            opponent.b.x = _local_state.Chat[c]["position"]["bullet"][0]
                            opponent.b.y = _local_state.Chat[c]["position"]["bullet"][1]
                            opponent.b.xv = _local_state.Chat[c]["velocity"]["bullet"][
                                0
                            ]
                            opponent.b.yv = _local_state.Chat[c]["velocity"]["bullet"][
                                1
                            ]
                            opponent.b.modifiedx = 1
                            opponent.b.modifiedy = 1
                            opponent.b.explosive = _local_state.Chat[c]["explosive"]
                # 			break

                if (
                    _local_state.Chat[c]["velocity"]["bullet"][0] == 0
                    and _local_state.Chat[c]["velocity"]["bullet"][1] == 0
                ):  # it must be back
                    opponent.b.hashit = 1  # should cause a place reset

                opponent.gun.angle = _local_state.Chat[c]["angle"]
                if _local_state.Chat[c]["hook"] == 1:
                    hookfire.play(distance(game_state.man, opponent))
                    opponent.hook.weregoing = 1  #
                    opponent.hook.pressingbutton3 = 1
                else:  # ieit is a "-"
                    opponent.hook.weregoing = 0
                    opponent.hook.framecount = 1
                    opponent.hook.pressingbutton3 = 0

                opponent.cross.x = _local_state.Chat[c]["position"]["hook"][0]
                opponent.cross.y = _local_state.Chat[c]["position"]["hook"][1]

                if _local_state.Chat[c]["clonestate"] == 1:
                    if not opponent.clone in game_state.d_sprite_list:
                        game_state.d_sprite_list.append(opponent.clone)
                        game_state.d_sprite_list.append(opponent.clone.hook)
                    opponent.clone.x, opponent.clone.y = (
                        _local_state.Chat[c]["position"]["clone"][0],
                        _local_state.Chat[c]["position"]["clone"][1],
                    )
                    opponent.clone.scale = _local_state.Chat[c]["clonescale"]

                    if _local_state.Chat[c]["clonehook"] == 1:
                        hookfire.play(distance(game_state.focused, opponent.clone))
                        opponent.clone.hook.weregoing = 1  #
                        opponent.clone.hook.pressingbutton3 = 1
                    else:  # ieit is a "-"
                        opponent.clone.hook.weregoing = 0
                        opponent.clone.hook.framecount = 1
                        opponent.clone.hook.pressingbutton3 = 0

                    opponent.hook.weregoing = 0
                else:
                    if opponent.clone in game_state.d_sprite_list:
                        game_state.d_sprite_list.remove(opponent.clone)
                        game_state.d_sprite_list.remove(opponent.clone.hook)

                opponent.clone.cross.x = _local_state.Chat[c]["position"]["clonehook"][
                    0
                ]
                opponent.clone.cross.y = _local_state.Chat[c]["position"]["clonehook"][
                    1
                ]

                opponent.gun3.flame.on = _local_state.Chat[c]["flame"]

                opponent.gun2.laser0.on = _local_state.Chat[c]["laser"]

                break  # as we have found one to update
            if opponent.name == 0:  # need to create another opponent
                opponent.name = c
                opponent.lastscale = opponent.scale
                opponent.timesinceupdate = 0
                game_state.grounds.append(
                    opponent
                )  # want this first;want test for movable object to hook onto to hook the person before the gun and bullet if possible
                opponent.array = pygame.surfarray.array2d(
                    opponent.image
                )  # could move to where opponent created
                opponent.gun = opponent.gunlist[0][0]  # redundant fixme
                opponent.b = opponent.gunlist[0][1][0]

                game_state.d_sprite_list += [opponent.flag, opponent.hook]
                for i in range(len(opponent.gunlist)):
                    if i != 4:  # remove the clone
                        for item in opponent.gunlist[i][1]:
                            game_state.d_sprite_list.append(item)  # ie the bullets
                game_state.d_sprite_list += [opponent.gunlist[0][0]]
                game_state.d_sprite_list += [opponent]

                #####################
                game_state.sprite_list += [opponent, opponent.flag]
                game_state.sprite_list += [opponent.hook, opponent.cross]

                for item in opponent.gunlist:
                    game_state.sprite_list.append(item[0])  # ie the guns

                for i in range(len(opponent.gunlist)):
                    for item in opponent.gunlist[i][1]:
                        game_state.sprite_list.append(item)  # ie the bullets

                break  # as we have found one to set

        continue  # redundant

    for ground in game_state.grounds:  # to need to remove an opponent
        if (
            ground in game_state.opponents
        ):  # this comes up with supposedly alive opponents (ie drawn opponents)
            found = 0  # because i dont know how to break out of 2 nested loops
            for c in _local_state.Chat:
                if c == ground.name:
                    found = 1
                    break
            if found == 0:
                ground.name = 0
                game_state.grounds.remove(ground)

                game_state.d_sprite_list.remove(ground.flag)
                game_state.d_sprite_list.remove(ground.hook)
                for i in range(len(ground.gunlist)):
                    if i != 4:  # remove the clone
                        for item in ground.gunlist[i][1]:
                            game_state.d_sprite_list.remove(item)  # ie the bullets
                game_state.d_sprite_list.remove(
                    ground.gunlist[ground.scroll % len(ground.gunlist)][0]
                )
                game_state.d_sprite_list.remove(ground)

                #####################

                game_state.sprite_list.remove(ground)
                game_state.sprite_list.remove(ground.flag)
                game_state.sprite_list.remove(ground.hook)
                game_state.sprite_list.remove(ground.cross)

                for item in ground.gunlist:
                    game_state.sprite_list.remove(item[0])  # ie the guns

                for i in range(len(ground.gunlist)):
                    for item in ground.gunlist[i][1]:
                        game_state.sprite_list.remove(item)  # ie the bullets

    return


def _transfer_data():
    for item in game_state.bots + [game_state.man]:  # sends all the data to the server
        send_data(
            client_server_sock,
            [
                "update",
                "=",
                {
                    "name": item.name,
                    "position": {
                        "man": [int(item.x), int(item.y)],
                        "bullet": [int(item.b.x), int(item.b.y)],
                        "hook": [int(item.cross.x), int(item.cross.y)],
                        "clone": [int(item.clone.x), int(item.clone.y)],
                        "clonehook": [int(item.clone.cross.x), int(item.clone.cross.y)],
                    },
                    "scale": int(item.scale),
                    "clonescale": int(item.clone.scale),
                    "velocity": {
                        "man": [int(item.xvlast), int(item.yvlast)],
                        "bullet": [int(item.b.xvlast), int(item.b.yvlast)],
                    },
                    "angle": item.gun.angle,
                    "explosive": item.b.explosive,
                    "clonestate": item.clone.state,
                    "gun": item.scroll,
                    "flame": item.gun3.flame.on,
                    "laser": item.gun2.laser0.on,
                    "hook": item.hook.firingstate,
                    "clonehook": item.clone.hook.firingstate,
                },
            ],
        )  # send your position
        _local_state.Chat = receive_data(client_server_sock)  # get data from server

    _deal_with_data()  # create a new ground setup basically

    for (
        item
    ) in game_state.list_of_deaths:  # process the deaths from the is_black function
        send_data(
            client_server_sock,
            [
                "update",
                "!",
                {
                    "name": item[0].name,
                    "killerscale": item[1].scale,
                    "killername": item[1].name,
                },
            ],
        )  # "-"#will be ignored by server for addding score
        receive_data(client_server_sock)
        game_state.list_of_deaths.remove(item)

    for (
        heartpiece
    ) in (
        game_state.hearts
    ):  # not really the right place for this to go in the data transfer thread, but it has the nice use of telling me when this thread has died, as the hearts dont change state

        if heartpiece.timesincelasthealth < 900:
            heartpiece.timesincelasthealth += 1
            heartpiece.catchcount = 0
        else:
            if heartpiece.fullstate == 0:
                heartpiece.image3 = heartpiece.image
                heartpiece.image = heartpiece.image2
                heartpiece.image2 = heartpiece.image3
                heartpiece.fullstate = 1
            if heartpiece.fullstate == 1:
                for item in game_state.home:
                    if (
                        distance(item, heartpiece)
                        <= heartpiece.width() / 2 + item.scale / 2
                    ):
                        if heartpiece.catchcount == 0:
                            gotlife.play(0)
                            if item is game_state.man:
                                game_state.blur = 0  # hacky
                            heartpiece.catchcount = 1
                        heartpiece.image3 = (
                            heartpiece.image
                        )  # doesnt work with scaling, shoudl replace original#fixme
                        heartpiece.image = heartpiece.image2
                        heartpiece.image2 = heartpiece.image3
                        heartpiece.timesincelasthealth = 0
                        send_data(
                            client_server_sock, ["update", "^", {"name": item.name}]
                        )  # should be based on scale fixme
                        receive_data(client_server_sock)
                        heartpiece.fullstate = 0
                        heartpiece.timesincelasthealth = 0
    for player in game_state.home:  # ie man and all bots
        if player.captured == 1:
            amountcaptured = 0
            for flag in player.flagbag:
                if amountcaptured == 0:
                    # returnedflag.play(distance(player, focused))#soudns awful
                    amountcaptured = 1
                player.flagbag.remove(flag)
                send_data(
                    client_server_sock,
                    ["update", "FC", {"name": flag.parent.name, "by": player.name}],
                )
                receive_data(client_server_sock)
            player.captured = 0
        if player.returned == 1:
            send_data(client_server_sock, ["update", "FR", {"name": player.name}])
            receive_data(client_server_sock)
            player.returned = 0
        for item in player.capturedlist:
            send_data(
                client_server_sock,
                ["update", "FO", {"name": item, "taker": player.name}],
            )
            receive_data(client_server_sock)
            player.capturedlist.remove(item)


def _mass_transfer():
    # try:
    while 1:
        game_state.clock.tick(20)
        # game_state.clock.tick(60) #maybe there should be some sort of ticking, but just thought try as fast as possible
        # time.sleep(0.016)
        if game_state.going_down_for_quit == 1:
            try:
                client_server_sock.settimeout(5)
                for homer in game_state.home:
                    for flag in homer.flagbag:
                        send_data(
                            client_server_sock,
                            [
                                "update",
                                "FD",
                                {"name": flag.parent.name, "where": [homer.x, homer.y]},
                            ],
                        )  # fixme could go wrong if someone is freefalling when they legitimately quit
                        receive_data(client_server_sock)

                # send_data(client_server_sock,["update","-",(man.name, "empty")]) #why is this necesary!, put it here instead of other thread
                # trash = receive_data(client_server_sock)

                for item in game_state.home:
                    send_data(client_server_sock, ["update", "-", {"name": item.name}])
                    receive_data(client_server_sock)
            except Exception as error:
                print("Could not complete server cleanup: {}".format(error))
            finally:
                try:
                    client_server_sock.close()
                finally:
                    global cleanupcomplete
                    cleanupcomplete = 1
            return
        else:
            _transfer_data()


# except:
# 	#print "SOMETHING HAS GONE HORRIBLY HORRIBLY WRONG, WILL TRY RECONNECTING" #fix me. what to do when the thread dies?
# 	#client_server_sock.disconnect(("2tt.dyndns.org",6317))
# 	#connect()
# 	_mass_transfer()#so if something goes wrong, it will just start it up again..... #except it doesnt work


def _set_name():
    nametmp = ""
    namecount = 0
    namelist = []
    while (namecount == 0) or (
        namecount == 1
        and (nametmp in namelist or nametmp == "-" or nametmp == "returnable")
    ):
        cont = True

        namelist = []
        # for i in range(0, len(_local_state.Chat)):
        # 	namelist.append(_local_state.Chat[i]["name"])
        for line in _local_state.Chat:
            namelist.append(line)
        while cont:
            if namecount == 0:
                nametmp = input("What is your screen name?  ")
            else:
                nametmp = input("Sorry, name already taken. Please enter a new one: ")
            namecount = 1
            for char in nametmp:
                if char != " ":
                    cont = False
                    break
    return nametmp


def initial_and_ongoing_transfer():
    if client_server_sock is None:
        return

    for player in game_state.home:
        # join the server
        send_data(
            client_server_sock, ["update", "+", {"name": player.name}]
        )  # empty data to turn it into a tuple, should be able to use a *
        receive_data(client_server_sock)

        send_data(client_server_sock, ["update", None])
        receive_data(client_server_sock)

    for player in game_state.home:
        send_data(
            client_server_sock,
            [
                "update",
                "Fsetstart",
                {"name": player.name, "init": [player.init.x, player.init.y]},
            ],
        )
        receive_data(client_server_sock)

    game_state.while_count = 0  # need this!
    _transfer_data()  # one head start of data transfer, probably not necessary
    six.moves._thread.start_new_thread(_mass_transfer, ())  # type: ignore[protected-member]


def cleanup_still_in_progress():
    return cleanupcomplete == 0


cleanupcomplete = 0

try:
    client_server_sock = _connect()
except OSError:
    client_server_sock = None

_local_state.Chat = []

if client_server_sock is None:
    print("server.py not running")
    name = "offline-" + "".join(
        random.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(12)
    )
    cleanupcomplete = 1
else:
    send_data(
        client_server_sock, ["update", "nomessage"]
    )  # empty unused message just to connect
    _local_state.Chat = receive_data(client_server_sock)  # get data from server
    name = _set_name()
