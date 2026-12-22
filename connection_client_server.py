from __future__ import annotations

import random
from typing import Any

from components.base import RGBColor
from game_state import display, input_state, runtime, wasm, world
from sound import fire, gotlife, hookfire, injure, play_size_change_sample
from utils import distance, make_collision_array, score_rank

if not wasm:
    import _thread

    from Net import receive_data, send_data, socket


class _LocalState:
    def __init__(self) -> None:
        self.scoreaverage = 0
        self.scores = [0]
        self.chat = []


_local_state = _LocalState()


def _connect() -> Any:
    client_server_sock_tmp = socket.socket()
    try:
        client_server_sock_tmp.connect(("localhost", 6317))
    except OSError:
        client_server_sock_tmp.close()
        raise
    return client_server_sock_tmp


def _deal_with_data() -> None:
    botcontinue = 0
    runtime.number_of_players = len(_local_state.chat)

    scoretotal = 0
    for c in _local_state.chat:
        scoretotal += _local_state.chat[c]["score"]
    _local_state.scoreaverage = scoretotal / runtime.number_of_players

    _local_state.scores = []
    for c in _local_state.chat:
        _local_state.scores.append(_local_state.chat[c]["score"])

    for c in _local_state.chat:
        for item in world.home:  # fixme rename the bot2
            if botcontinue == 0:
                if c == item.name:  # stuff for me
                    botcontinue = 1
                    # if c[8][1] == "r":
                    # 	send_data(client_server_sock,["update","FR",(name, "empty"), (man.init.x, man.init.y)])

                    flagowner = 0
                    for opponent2 in world.opponents + world.bots + [world.man]:
                        if opponent2 is not item:  # not checking itself#unecessary
                            if opponent2.name == _local_state.chat[c]["flag"]["owner"]:
                                item.flag.holder = opponent2
                                flagowner = 1
                                item.flag.flagtaken = True
                    if flagowner == 0:
                        item.flag.holder = 0
                        item.flag.pos.update(
                            _local_state.chat[c]["flag"]["current"][0],
                            _local_state.chat[c]["flag"]["current"][1],
                        )
                        item.flag.flagtaken = False

                    if _local_state.chat[c]["health"] < item.lasthealth:
                        item.scalel = 0  # little hack to make colors update
                        injure.play(0)

                        if display.blurring:
                            if item is world.man:
                                # front.blur = 1
                                display.blur = 1

                    item.lasthealth = _local_state.chat[c]["health"]

                    item.score = _local_state.chat[c]["score"]
                    item.position = score_rank(item.score, _local_state.scores)

                    if _local_state.chat[c]["health"] == 0:  # ie dead
                        if item is world.man:
                            display.blur = 0  # hacky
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
                                        "where": [item.pos.x, item.pos.y],
                                    },
                                ],
                            )
                            receive_data(client_server_sock)
                        # flag.flagtaken = 0
                        # flag.holder = None
                        item.pos.update(item.init)
                        item.v.update(0, 0)
                        item.modified.update(1, 1)
                        item.force.update(0, 0)
                        item.hook.weregoing = False
                        item.scale = 30
                        item.b.hashit = True

                        item.scalel = 0
                        item.colorl = RGBColor(
                            0, 0, 0
                        )  # little hack to make colors update

                        send_data(
                            client_server_sock, ["update", "*", {"name": item.name}]
                        )
                        receive_data(client_server_sock)
                        gotlife.play(distance(world.man.pos, item.pos))

        if botcontinue == 1:
            botcontinue = 0
            continue  # uncomment this will turn off seeing network image of bots#not redundant

        for opponent in world.opponents:
            if opponent.name == c:
                opponent.scroll = _local_state.chat[c]["gun"]
                if opponent.scroll != opponent.lastscroll:
                    opponent.gun = opponent.gunlist[
                        opponent.scroll % len(opponent.gunlist)
                    ][0]
                    opponent.b = opponent.gunlist[
                        opponent.scroll % len(opponent.gunlist)
                    ][1][0]
                    display.d_sprite_list[
                        display.d_sprite_list.index(
                            opponent.gunlist[
                                opponent.lastscroll % len(opponent.gunlist)
                            ][0]
                        )
                    ] = opponent.gunlist[opponent.scroll % len(opponent.gunlist)][0]
                opponent.lastscroll = opponent.scroll

                flagowner = 0
                for opponent2 in world.opponents:  # and man?
                    if opponent2.name == _local_state.chat[c]["flag"]["owner"]:
                        opponent.flag.holder = opponent2
                        opponent.flag.flagtaken = True
                        flagowner = 1

                if flagowner == 0:
                    if world.man.name == _local_state.chat[c]["flag"]["owner"]:
                        opponent.flag.holder = world.man
                        opponent.flag.flagtaken = True
                        flagowner = 1

                if flagowner == 0:
                    opponent.flag.holder = 0
                    opponent.flag.pos.update(
                        _local_state.chat[c]["flag"]["current"][0],
                        _local_state.chat[c]["flag"]["current"][1],
                    )
                    opponent.flag.flagtaken = False

                opponent.score = _local_state.chat[c]["score"]
                opponent.position = score_rank(opponent.score, _local_state.scores)
                if _local_state.chat[c]["health"] < opponent.lasthealth:
                    injure.play(distance(world.man.pos, opponent.pos))

                if _local_state.chat[c]["health"] > opponent.lasthealth:
                    gotlife.play(distance(world.man.pos, opponent.pos))

                opponent.lasthealth = _local_state.chat[c]["health"]

                opponent.scale = _local_state.chat[c]["scale"]
                try:
                    if opponent.scale != opponent.lastscale:
                        if runtime.while_count % 2 == 0:  # and 1 == 2:
                            # probably should have the sound belonging to the opponent
                            play_size_change_sample(
                                opponent.sound,
                                opponent.scale,
                                distance(opponent.pos, world.man.pos),
                            )
                except Exception:
                    pass
                opponent.lastscale = opponent.scale

                opponent.v.update(
                    _local_state.chat[c]["velocity"]["man"][0],
                    _local_state.chat[c]["velocity"]["man"][1],
                )

                opponent.pos.update(
                    _local_state.chat[c]["position"]["man"][0],
                    _local_state.chat[c]["position"]["man"][1],
                )

                opponent.timesinceupdate = 0

                if _local_state.chat[c]["clonestate"] == 0:
                    if (
                        _local_state.chat[c]["velocity"]["bullet"][0] != 0
                        or _local_state.chat[c]["velocity"]["bullet"][1] != 0
                    ) and opponent.b.hashit:  # send out bullet
                        fire.play(distance(world.man.pos, opponent.pos))

                        if opponent.b.hashit:
                            opponent.b.hashit = False
                            opponent.b.pos.update(
                                _local_state.chat[c]["position"]["bullet"][0],
                                _local_state.chat[c]["position"]["bullet"][1],
                            )
                            opponent.b.v.update(
                                _local_state.chat[c]["velocity"]["bullet"][0],
                                _local_state.chat[c]["velocity"]["bullet"][1],
                            )
                            opponent.b.modified.update(1, 1)
                            opponent.b.explosive = _local_state.chat[c]["explosive"]
                # 			break

                if (
                    _local_state.chat[c]["velocity"]["bullet"][0] == 0
                    and _local_state.chat[c]["velocity"]["bullet"][1] == 0
                ):  # it must be back
                    opponent.b.hashit = True  # should cause a place reset

                opponent.gun.angle = _local_state.chat[c]["angle"]
                if _local_state.chat[c]["hook"] == 1:
                    hookfire.play(distance(world.man.pos, opponent.pos))
                    opponent.hook.weregoing = True
                    opponent.hook.pressingbutton3 = True
                else:  # ieit is a "-"
                    opponent.hook.weregoing = False
                    opponent.hook.framecount = 1
                    opponent.hook.pressingbutton3 = False

                opponent.cross.pos.update(
                    _local_state.chat[c]["position"]["hook"][0],
                    _local_state.chat[c]["position"]["hook"][1],
                )

                if _local_state.chat[c]["clonestate"] == 1:
                    if not opponent.clone in display.d_sprite_list:
                        display.d_sprite_list.append(opponent.clone)
                        display.d_sprite_list.append(opponent.clone.hook)
                    opponent.clone.pos.update(
                        _local_state.chat[c]["position"]["clone"][0],
                        _local_state.chat[c]["position"]["clone"][1],
                    )
                    opponent.clone.scale = _local_state.chat[c]["clonescale"]

                    if _local_state.chat[c]["clonehook"] == 1:
                        hookfire.play(
                            distance(input_state.focused.pos, opponent.clone.pos)
                        )
                        opponent.clone.hook.weregoing = True
                        opponent.clone.hook.pressingbutton3 = True
                    else:  # ieit is a "-"
                        opponent.clone.hook.weregoing = False
                        opponent.clone.hook.framecount = 1
                        opponent.clone.hook.pressingbutton3 = False

                    opponent.hook.weregoing = False
                else:
                    if opponent.clone in display.d_sprite_list:
                        display.d_sprite_list.remove(opponent.clone)
                        display.d_sprite_list.remove(opponent.clone.hook)

                opponent.clone.cross.pos.update(
                    _local_state.chat[c]["position"]["clonehook"][0],
                    _local_state.chat[c]["position"]["clonehook"][1],
                )

                opponent.gun3.flame.on = _local_state.chat[c]["flame"]

                opponent.gun2.laser0.on = _local_state.chat[c]["laser"]

                break  # as we have found one to update
            if opponent.name == 0:  # need to create another opponent
                opponent.name = c
                opponent.lastscale = opponent.scale
                opponent.timesinceupdate = 0
                world.grounds.append(
                    opponent
                )  # want this first;want test for movable object to hook onto to hook the person before the gun and bullet if possible
                opponent.array = make_collision_array(
                    opponent.image
                )  # could move to where opponent created
                opponent.gun = opponent.gunlist[0][0]  # redundant fixme
                opponent.b = opponent.gunlist[0][1][0]

                display.d_sprite_list += [opponent.flag, opponent.hook]
                for i in range(len(opponent.gunlist)):
                    if i != 4:  # remove the clone
                        for item in opponent.gunlist[i][1]:
                            display.d_sprite_list.append(item)  # ie the bullets
                display.d_sprite_list += [opponent.gunlist[0][0]]
                display.d_sprite_list += [opponent]

                #####################
                display.sprite_list += [opponent, opponent.flag]
                display.sprite_list += [opponent.hook, opponent.cross]

                for item in opponent.gunlist:
                    display.sprite_list.append(item[0])  # ie the guns

                for i in range(len(opponent.gunlist)):
                    for item in opponent.gunlist[i][1]:
                        display.sprite_list.append(item)  # ie the bullets

                break  # as we have found one to set

        continue  # redundant

    for ground in world.grounds:  # to need to remove an opponent
        if (
            ground in world.opponents
        ):  # this comes up with supposedly alive opponents (ie drawn opponents)
            found = 0  # because i dont know how to break out of 2 nested loops
            for c in _local_state.chat:
                if c == ground.name:
                    found = 1
                    break
            if found == 0:
                ground.name = 0
                world.grounds.remove(ground)

                display.d_sprite_list.remove(ground.flag)
                display.d_sprite_list.remove(ground.hook)
                for i in range(len(ground.gunlist)):
                    if i != 4:  # remove the clone
                        for item in ground.gunlist[i][1]:
                            display.d_sprite_list.remove(item)  # ie the bullets
                display.d_sprite_list.remove(
                    ground.gunlist[ground.scroll % len(ground.gunlist)][0]
                )
                display.d_sprite_list.remove(ground)

                #####################

                display.sprite_list.remove(ground)
                display.sprite_list.remove(ground.flag)
                display.sprite_list.remove(ground.hook)
                display.sprite_list.remove(ground.cross)

                for item in ground.gunlist:
                    display.sprite_list.remove(item[0])  # ie the guns

                for i in range(len(ground.gunlist)):
                    for item in ground.gunlist[i][1]:
                        display.sprite_list.remove(item)  # ie the bullets


def _transfer_data() -> None:
    for item in world.bots + [world.man]:  # sends all the data to the server
        send_data(
            client_server_sock,
            [
                "update",
                "=",
                {
                    "name": item.name,
                    "position": {
                        "man": [int(item.pos.x), int(item.pos.y)],
                        "bullet": [int(item.b.pos.x), int(item.b.pos.y)],
                        "hook": [int(item.cross.pos.x), int(item.cross.pos.y)],
                        "clone": [int(item.clone.pos.x), int(item.clone.pos.y)],
                        "clonehook": [
                            int(item.clone.cross.pos.x),
                            int(item.clone.cross.pos.y),
                        ],
                    },
                    "scale": int(item.scale),
                    "clonescale": int(item.clone.scale),
                    "velocity": {
                        "man": [int(item.last_vel.x), int(item.last_vel.y)],
                        "bullet": [int(item.b.last_vel.x), int(item.b.last_vel.y)],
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
        _local_state.chat = receive_data(client_server_sock)  # get data from server

    _deal_with_data()  # create a new ground setup basically

    for item in world.list_of_deaths:  # process the deaths from the is_black function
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
        world.list_of_deaths.remove(item)

    for (
        heartpiece
    ) in (
        world.hearts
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
                for item in world.home:
                    if (
                        distance(item.pos, heartpiece.pos)
                        <= heartpiece.width() / 2 + item.scale / 2
                    ):
                        if heartpiece.catchcount == 0:
                            gotlife.play(0)
                            if item is world.man:
                                display.blur = 0  # hacky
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
    for player in world.home:  # ie man and all bots
        if player.captured:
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
            player.captured = False
        if player.returned:
            send_data(client_server_sock, ["update", "FR", {"name": player.name}])
            receive_data(client_server_sock)
            player.returned = False
        for item in player.capturedlist:
            send_data(
                client_server_sock,
                ["update", "FO", {"name": item, "taker": player.name}],
            )
            receive_data(client_server_sock)
            player.capturedlist.remove(item)


def _mass_transfer() -> None:
    # try:
    while 1:
        display.clock.tick(20)
        # display.clock.tick(60) #maybe there should be some sort of ticking, but just thought try as fast as possible
        # time.sleep(0.016)
        if runtime.going_down_for_quit:
            try:
                client_server_sock.settimeout(5)
                for homer in world.home:
                    for flag in homer.flagbag:
                        send_data(
                            client_server_sock,
                            [
                                "update",
                                "FD",
                                {
                                    "name": flag.parent.name,
                                    "where": [homer.pos.x, homer.pos.y],
                                },
                            ],
                        )  # fixme could go wrong if someone is freefalling when they legitimately quit
                        receive_data(client_server_sock)

                # send_data(client_server_sock,["update","-",(man.name, "empty")]) #why is this necesary!, put it here instead of other thread
                # trash = receive_data(client_server_sock)

                for item in world.home:
                    send_data(client_server_sock, ["update", "-", {"name": item.name}])
                    receive_data(client_server_sock)
            except Exception as error:
                print(f"Could not complete server cleanup: {error}")
            finally:
                try:
                    client_server_sock.close()
                finally:
                    global cleanupcomplete
                    cleanupcomplete = 1
            return
        else:
            _transfer_data()


def _set_name() -> None:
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
        for line in _local_state.chat:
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


def initial_and_ongoing_transfer() -> None:
    if wasm:
        return
    if client_server_sock is None:
        return

    for player in world.home:
        # join the server
        send_data(
            client_server_sock, ["update", "+", {"name": player.name}]
        )  # empty data to turn it into a tuple, should be able to use a *
        receive_data(client_server_sock)

        send_data(client_server_sock, ["update", None])
        receive_data(client_server_sock)

    for player in world.home:
        send_data(
            client_server_sock,
            [
                "update",
                "Fsetstart",
                {"name": player.name, "init": [player.init.x, player.init.y]},
            ],
        )
        receive_data(client_server_sock)

    runtime.while_count = 0  # need this!
    _transfer_data()  # one head start of data transfer, probably not necessary
    _thread.start_new_thread(_mass_transfer, ())


def cleanup_still_in_progress() -> None:
    if wasm:
        return False
    return cleanupcomplete == 0


cleanupcomplete = 0

if wasm:
    client_server_sock = None
    cleanupcomplete = 1
    name = "offline-wasm"
else:
    try:
        client_server_sock = _connect()
    except OSError:
        client_server_sock = None

_local_state.chat = []

if not wasm and client_server_sock is None:
    print("server.py not running")
    name = "offline-" + "".join(
        random.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(12)
    )
    cleanupcomplete = 1
elif not wasm:
    send_data(
        client_server_sock, ["update", "nomessage"]
    )  # empty unused message just to connect
    _local_state.chat = receive_data(client_server_sock)  # get data from server
    name = _set_name()
