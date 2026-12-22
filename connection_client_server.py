from __future__ import annotations

import random
from typing import Any

from components.rgb_color import RGBColor
from game_state import display, input_state, runtime, wasm, world
from protocol import (
    ACTION_UPDATE,
    DAMAGE,
    FLAG_CAPTURE,
    FLAG_DROP,
    FLAG_RETURN,
    FLAG_SET_START,
    FLAG_TAKE,
    HEAL,
    JOIN,
    LEAVE,
    NO_MESSAGE,
    RESET_HEALTH,
    SYNC,
    FLAG_OWNER_NONE,
    FLAG_OWNER_RETURNABLE,
    ANGLE,
    BULLET,
    BY,
    CLONE,
    CLONE_HOOK,
    CLONE_SCALE,
    CLONE_STATE,
    CURRENT,
    EXPLOSIVE,
    FLAG,
    FLAME,
    GUN,
    HEALTH,
    HOOK,
    INIT,
    KILLER_NAME,
    KILLER_SCALE,
    LASER,
    MAN,
    NAME,
    OWNER,
    POSITION,
    SCALE,
    SCORE,
    TAKER,
    VELOCITY,
    WHERE,
    SERVER_HOST,
    SERVER_PORT,
)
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
        client_server_sock_tmp.connect((SERVER_HOST, SERVER_PORT))
    except OSError:
        client_server_sock_tmp.close()
        raise
    return client_server_sock_tmp


def _deal_with_data() -> None:
    botcontinue = 0
    runtime.number_of_players = len(_local_state.chat)

    scoretotal = 0
    for c in _local_state.chat:
        scoretotal += _local_state.chat[c][SCORE]
    _local_state.scoreaverage = scoretotal / runtime.number_of_players

    _local_state.scores = []
    for c in _local_state.chat:
        _local_state.scores.append(_local_state.chat[c][SCORE])

    for c in _local_state.chat:
        for item in world.home:  # fixme rename the bot2
            if botcontinue == 0:
                if c == item.name:  # stuff for me
                    botcontinue = 1
                    # if c[8][1] == "r":
                    # 	send_data(client_server_sock,[ACTION_UPDATE,FLAG_RETURN,(name, "empty"), (man.init.x, man.init.y)])

                    flagowner = 0
                    for opponent2 in world.opponents + world.bots + [world.man]:
                        if opponent2 is not item:  # not checking itself#unecessary
                            if opponent2.name == _local_state.chat[c][FLAG][OWNER]:
                                item.flag.holder = opponent2
                                flagowner = 1
                                item.flag.flag_taken = True
                    if flagowner == 0:
                        item.flag.holder = 0
                        item.flag.pos.update(
                            _local_state.chat[c][FLAG][CURRENT][0],
                            _local_state.chat[c][FLAG][CURRENT][1],
                        )
                        item.flag.flag_taken = False

                    if _local_state.chat[c][HEALTH] < item.last_health:
                        item.prev_scale = 0  # little hack to make colors update
                        injure.play(0)

                        if display.blurring:
                            if item is world.man:
                                # front.blur = 1
                                display.blur = 1

                    item.last_health = _local_state.chat[c][HEALTH]

                    item.score = _local_state.chat[c][SCORE]
                    item.position = score_rank(item.score, _local_state.scores)

                    if _local_state.chat[c][HEALTH] == 0:  # ie dead
                        if item is world.man:
                            display.blur = 0  # hacky
                        item.target_found = 0
                        # print "resetting position"

                        for flag in item.flag_bag:
                            item.flag_bag.remove(flag)
                            send_data(
                                client_server_sock,
                                [
                                    ACTION_UPDATE,
                                    FLAG_DROP,
                                    {
                                        NAME: flag.parent.name,
                                        WHERE: [item.pos.x, item.pos.y],
                                    },
                                ],
                            )
                            receive_data(client_server_sock)
                        # flag.flag_taken = 0
                        # flag.holder = None
                        item.pos.update(item.init)
                        item.v.update(0, 0)
                        item.modified.update(1, 1)
                        item.force.update(0, 0)
                        item.hook.were_going = False
                        item.scale = 30
                        item.b.has_hit = True

                        item.prev_scale = 0
                        item.prev_color = RGBColor(
                            0, 0, 0
                        )  # little hack to make colors update

                        send_data(
                            client_server_sock, [ACTION_UPDATE, RESET_HEALTH, {NAME: item.name}]
                        )
                        receive_data(client_server_sock)
                        gotlife.play(distance(world.man.pos, item.pos))

        if botcontinue == 1:
            botcontinue = 0
            continue  # uncomment this will turn off seeing network image of bots#not redundant

        for opponent in world.opponents:
            if opponent.name == c:
                opponent.scroll = _local_state.chat[c][GUN]
                if opponent.scroll != opponent.last_scroll:
                    slot = opponent.gun_list[opponent.scroll % len(opponent.gun_list)]
                    last_slot = opponent.gun_list[
                        opponent.last_scroll % len(opponent.gun_list)
                    ]
                    opponent.gun = slot.gun
                    opponent.b = slot.projectiles[0]
                    display.d_sprite_list[
                        display.d_sprite_list.index(last_slot.gun)
                    ] = slot.gun
                opponent.last_scroll = opponent.scroll

                flagowner = 0
                for opponent2 in world.opponents:  # and man?
                    if opponent2.name == _local_state.chat[c][FLAG][OWNER]:
                        opponent.flag.holder = opponent2
                        opponent.flag.flag_taken = True
                        flagowner = 1

                if flagowner == 0:
                    if world.man.name == _local_state.chat[c][FLAG][OWNER]:
                        opponent.flag.holder = world.man
                        opponent.flag.flag_taken = True
                        flagowner = 1

                if flagowner == 0:
                    opponent.flag.holder = 0
                    opponent.flag.pos.update(
                        _local_state.chat[c][FLAG][CURRENT][0],
                        _local_state.chat[c][FLAG][CURRENT][1],
                    )
                    opponent.flag.flag_taken = False

                opponent.score = _local_state.chat[c][SCORE]
                opponent.position = score_rank(opponent.score, _local_state.scores)
                if _local_state.chat[c][HEALTH] < opponent.last_health:
                    injure.play(distance(world.man.pos, opponent.pos))

                if _local_state.chat[c][HEALTH] > opponent.last_health:
                    gotlife.play(distance(world.man.pos, opponent.pos))

                opponent.last_health = _local_state.chat[c][HEALTH]

                opponent.scale = _local_state.chat[c][SCALE]
                try:
                    if opponent.scale != opponent.last_scale:
                        if runtime.while_count % 2 == 0:  # and 1 == 2:
                            # probably should have the sound belonging to the opponent
                            play_size_change_sample(
                                opponent.sound,
                                opponent.scale,
                                distance(opponent.pos, world.man.pos),
                            )
                except Exception:
                    pass
                opponent.last_scale = opponent.scale

                opponent.v.update(
                    _local_state.chat[c][VELOCITY][MAN][0],
                    _local_state.chat[c][VELOCITY][MAN][1],
                )

                opponent.pos.update(
                    _local_state.chat[c][POSITION][MAN][0],
                    _local_state.chat[c][POSITION][MAN][1],
                )

                opponent.time_since_update = 0

                if _local_state.chat[c][CLONE_STATE] == 0:
                    if (
                        _local_state.chat[c][VELOCITY][BULLET][0] != 0
                        or _local_state.chat[c][VELOCITY][BULLET][1] != 0
                    ) and opponent.b.has_hit:  # send out bullet
                        fire.play(distance(world.man.pos, opponent.pos))

                        if opponent.b.has_hit:
                            opponent.b.has_hit = False
                            opponent.b.pos.update(
                                _local_state.chat[c][POSITION][BULLET][0],
                                _local_state.chat[c][POSITION][BULLET][1],
                            )
                            opponent.b.v.update(
                                _local_state.chat[c][VELOCITY][BULLET][0],
                                _local_state.chat[c][VELOCITY][BULLET][1],
                            )
                            opponent.b.modified.update(1, 1)
                            opponent.b.explosive = _local_state.chat[c][EXPLOSIVE]
                # 			break

                if (
                    _local_state.chat[c][VELOCITY][BULLET][0] == 0
                    and _local_state.chat[c][VELOCITY][BULLET][1] == 0
                ):  # it must be back
                    opponent.b.has_hit = True  # should cause a place reset

                opponent.gun.angle = _local_state.chat[c][ANGLE]
                if _local_state.chat[c][HOOK] == 1:
                    hookfire.play(distance(world.man.pos, opponent.pos))
                    opponent.hook.were_going = True
                    opponent.hook.pressing_button3 = True
                else:  # ieit is a "-"
                    opponent.hook.were_going = False
                    opponent.hook.frame_count = 1
                    opponent.hook.pressing_button3 = False

                opponent.cross.pos.update(
                    _local_state.chat[c][POSITION][HOOK][0],
                    _local_state.chat[c][POSITION][HOOK][1],
                )

                if _local_state.chat[c][CLONE_STATE] == 1:
                    if not opponent.clone in display.d_sprite_list:
                        display.d_sprite_list.append(opponent.clone)
                        display.d_sprite_list.append(opponent.clone.hook)
                    opponent.clone.pos.update(
                        _local_state.chat[c][POSITION][CLONE][0],
                        _local_state.chat[c][POSITION][CLONE][1],
                    )
                    opponent.clone.scale = _local_state.chat[c][CLONE_SCALE]

                    if _local_state.chat[c][CLONE_HOOK] == 1:
                        hookfire.play(
                            distance(input_state.focused.pos, opponent.clone.pos)
                        )
                        opponent.clone.hook.were_going = True
                        opponent.clone.hook.pressing_button3 = True
                    else:  # ieit is a "-"
                        opponent.clone.hook.were_going = False
                        opponent.clone.hook.frame_count = 1
                        opponent.clone.hook.pressing_button3 = False

                    opponent.hook.were_going = False
                else:
                    if opponent.clone in display.d_sprite_list:
                        display.d_sprite_list.remove(opponent.clone)
                        display.d_sprite_list.remove(opponent.clone.hook)

                opponent.clone.cross.pos.update(
                    _local_state.chat[c][POSITION][CLONE_HOOK][0],
                    _local_state.chat[c][POSITION][CLONE_HOOK][1],
                )

                opponent.gun_list[3].gun.flame.on = _local_state.chat[c][FLAME]

                opponent.gun_list[2].gun.laser0.on = _local_state.chat[c][LASER]

                break  # as we have found one to update
            if opponent.name == 0:  # need to create another opponent
                opponent.name = c
                opponent.last_scale = opponent.scale
                opponent.time_since_update = 0
                world.grounds.append(
                    opponent
                )  # want this first;want test for movable object to hook onto to hook the person before the gun and bullet if possible
                opponent.array = make_collision_array(
                    opponent.image
                )  # could move to where opponent created
                opponent.gun = opponent.gun_list[0].gun  # redundant fixme
                opponent.b = opponent.gun_list[0].projectiles[0]

                display.d_sprite_list += [opponent.flag, opponent.hook]
                for i, slot in enumerate(opponent.gun_list):
                    if i != 4:  # remove the clone
                        display.d_sprite_list.extend(slot.projectiles)  # ie the bullets
                display.d_sprite_list += [opponent.gun_list[0].gun]
                display.d_sprite_list += [opponent]

                #####################
                display.sprite_list += [opponent, opponent.flag]
                display.sprite_list += [opponent.hook, opponent.cross]

                for slot in opponent.gun_list:
                    display.sprite_list.append(slot.gun)  # ie the guns

                for slot in opponent.gun_list:
                    display.sprite_list.extend(slot.projectiles)  # ie the bullets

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
                for i, slot in enumerate(ground.gun_list):
                    if i != 4:  # remove the clone
                        for item in slot.projectiles:
                            display.d_sprite_list.remove(item)  # ie the bullets
                display.d_sprite_list.remove(
                    ground.gun_list[ground.scroll % len(ground.gun_list)].gun
                )
                display.d_sprite_list.remove(ground)

                #####################

                display.sprite_list.remove(ground)
                display.sprite_list.remove(ground.flag)
                display.sprite_list.remove(ground.hook)
                display.sprite_list.remove(ground.cross)

                for slot in ground.gun_list:
                    display.sprite_list.remove(slot.gun)  # ie the guns

                for slot in ground.gun_list:
                    for item in slot.projectiles:
                        display.sprite_list.remove(item)  # ie the bullets


def _transfer_data() -> None:
    for item in world.bots + [world.man]:  # sends all the data to the server
        send_data(
            client_server_sock,
            [
                ACTION_UPDATE,
                SYNC,
                {
                    NAME: item.name,
                    POSITION: {
                        MAN: [int(item.pos.x), int(item.pos.y)],
                        BULLET: [int(item.b.pos.x), int(item.b.pos.y)],
                        HOOK: [int(item.cross.pos.x), int(item.cross.pos.y)],
                        CLONE: [int(item.clone.pos.x), int(item.clone.pos.y)],
                        CLONE_HOOK: [
                            int(item.clone.cross.pos.x),
                            int(item.clone.cross.pos.y),
                        ],
                    },
                    SCALE: int(item.scale),
                    CLONE_SCALE: int(item.clone.scale),
                    VELOCITY: {
                        MAN: [int(item.last_vel.x), int(item.last_vel.y)],
                        BULLET: [int(item.b.last_vel.x), int(item.b.last_vel.y)],
                    },
                    ANGLE: item.gun.angle,
                    EXPLOSIVE: item.b.explosive,
                    CLONE_STATE: item.clone.state,
                    GUN: item.scroll,
                    FLAME: item.gun_list[3].gun.flame.on,
                    LASER: item.gun_list[2].gun.laser0.on,
                    HOOK: item.hook.firing_state,
                    CLONE_HOOK: item.clone.hook.firing_state,
                },
            ],
        )  # send your position
        _local_state.chat = receive_data(client_server_sock)  # get data from server

    _deal_with_data()  # create a new ground setup basically

    for item in world.list_of_deaths:  # process the deaths from the is_black function
        send_data(
            client_server_sock,
            [
                ACTION_UPDATE,
                DAMAGE,
                {
                    NAME: item[0].name,
                    KILLER_SCALE: item[1].scale,
                    KILLER_NAME: item[1].name,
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
        if heartpiece.time_since_last_health < 900:
            heartpiece.time_since_last_health += 1
            heartpiece.catch_count = 0
        else:
            if heartpiece.full_state == 0:
                heartpiece.image3 = heartpiece.image
                heartpiece.image = heartpiece.image2
                heartpiece.image2 = heartpiece.image3
                heartpiece.full_state = 1
            if heartpiece.full_state == 1:
                for item in world.home:
                    if (
                        distance(item.pos, heartpiece.pos)
                        <= heartpiece.width() / 2 + item.scale / 2
                    ):
                        if heartpiece.catch_count == 0:
                            gotlife.play(0)
                            if item is world.man:
                                display.blur = 0  # hacky
                            heartpiece.catch_count = 1
                        heartpiece.image3 = (
                            heartpiece.image
                        )  # doesnt work with scaling, shoudl replace original#fixme
                        heartpiece.image = heartpiece.image2
                        heartpiece.image2 = heartpiece.image3
                        heartpiece.time_since_last_health = 0
                        send_data(
                            client_server_sock, [ACTION_UPDATE, HEAL, {NAME: item.name}]
                        )  # should be based on scale fixme
                        receive_data(client_server_sock)
                        heartpiece.full_state = 0
                        heartpiece.time_since_last_health = 0
    for player in world.home:  # ie man and all bots
        if player.captured:
            amountcaptured = 0
            for flag in player.flag_bag:
                if amountcaptured == 0:
                    # returnedflag.play(distance(player, focused))#soudns awful
                    amountcaptured = 1
                player.flag_bag.remove(flag)
                send_data(
                    client_server_sock,
                    [ACTION_UPDATE, FLAG_CAPTURE, {NAME: flag.parent.name, BY: player.name}],
                )
                receive_data(client_server_sock)
            player.captured = False
        if player.returned:
            send_data(client_server_sock, [ACTION_UPDATE, FLAG_RETURN, {NAME: player.name}])
            receive_data(client_server_sock)
            player.returned = False
        for item in player.captured_list:
            send_data(
                client_server_sock,
                [ACTION_UPDATE, FLAG_TAKE, {NAME: item, TAKER: player.name}],
            )
            receive_data(client_server_sock)
            player.captured_list.remove(item)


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
                    for flag in homer.flag_bag:
                        send_data(
                            client_server_sock,
                            [
                                ACTION_UPDATE,
                                FLAG_DROP,
                                {
                                    NAME: flag.parent.name,
                                    WHERE: [homer.pos.x, homer.pos.y],
                                },
                            ],
                        )  # fixme could go wrong if someone is freefalling when they legitimately quit
                        receive_data(client_server_sock)

                # send_data(client_server_sock,[ACTION_UPDATE,"-",(man.name, "empty")]) #why is this necesary!, put it here instead of other thread
                # trash = receive_data(client_server_sock)

                for item in world.home:
                    send_data(
                        client_server_sock, [ACTION_UPDATE, LEAVE, {NAME: item.name}]
                    )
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
        and (
            nametmp in namelist
            or nametmp == FLAG_OWNER_NONE
            or nametmp == FLAG_OWNER_RETURNABLE
        )
    ):
        cont = True

        namelist = []
        # for i in range(0, len(_local_state.Chat)):
        # 	namelist.append(_local_state.Chat[i][NAME])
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
            client_server_sock, [ACTION_UPDATE, JOIN, {NAME: player.name}]
        )  # empty data to turn it into a tuple, should be able to use a *
        receive_data(client_server_sock)

        send_data(client_server_sock, [ACTION_UPDATE, None])
        receive_data(client_server_sock)

    for player in world.home:
        send_data(
            client_server_sock,
            [
                ACTION_UPDATE,
                FLAG_SET_START,
                {NAME: player.name, INIT: [player.init.x, player.init.y]},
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
        client_server_sock, [ACTION_UPDATE, NO_MESSAGE]
    )  # empty unused message just to connect
    _local_state.chat = receive_data(client_server_sock)  # get data from server
    name = _set_name()
