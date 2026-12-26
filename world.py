from __future__ import annotations

from pygame import Vector2
from typing import TYPE_CHECKING

import config
from display import display
from utils import collision_pixel_is_solid, make_collision_array, objects_are_related

if TYPE_CHECKING:
    from components.base import Base
    from components.other_player import OtherPlayer

NUM_HEARTS = 8


class World:
    def __init__(self) -> None:
        self.clones = []
        self.visual_map = None
        self.collision_map = None
        self.roadmap = None
        self.man = None
        self.cursor = None
        self.solids = []
        self.man_and_bots = []
        self.bots = []
        self.potential_opponents = []
        self.players = []
        self.list_of_deaths = []
        self.hearts = []
        self.draw_list = []
        self.update_list = []

    def initialize(self) -> None:
        """Build the map, players, world objects, render/update lists, and initial spawns."""
        self._setup_map()
        self._setup_players()
        self._setup_world_objects()
        self._setup_draw_list()
        self._setup_update_list()
        self._spawn_entities()

    def _setup_map(self) -> None:
        """Load the visual map (drawn on screen) and collision map (used for hit testing)."""
        from components.ground import Ground

        scene = config.SCENE
        # hack for ease: unless we are doing blurring, may as well leave as True,
        # but really depends on whether front background is transparent, or a pattern. transparent needs mask
        display.needs_mask = scene == config.TRANSPARENT_MASK_SCENE
        self.visual_map = Ground(f"map{scene}front.png")
        if not display.needs_mask:
            self.visual_map.original = self.visual_map.original.convert(display.canvas)
        self.collision_map = Ground(f"map{scene}back.png")

        # Both maps share the same world-space width (4800px; 6400px for map2) so collision and visuals align 1:1
        self.collision_map.scale = config.MAP_SCALE
        self.visual_map.scale = config.MAP_SCALE

    def _setup_players(self) -> None:
        """Create the local player and optional bots with equipment."""
        import network
        from components.bot import Bot
        from components.man import Man
        from input_handler import input_state

        self.man = Man("man.png")
        input_state.focused = self.man
        self.man.name = network.name

        if config.BOTS_ENABLED:
            bot_scale = (
                config.DEFAULT_PLAYER_SCALE
                if config.BOT_USE_PHYSICS
                else config.DEFAULT_BOT_SCALE
            )
            self.bots = []
            for i in range(config.NUM_BOTS):
                bot = Bot("man.png")
                bot.scale = bot_scale
                bot.name = f"{network.name}bot-{i + 1}"
                self.bots.append(bot)
        else:
            self.bots = []
        self.man_and_bots = [self.man, *self.bots]
        from runtime import runtime

        runtime.number_of_players = len(self.man_and_bots)

        self.potential_opponents = []
        self.players = list(self.man_and_bots)

        for player in self.players:
            player.setup_equipment()

    def _setup_world_objects(self) -> None:
        """Build collision arrays for solid surfaces and create health pickups and the aiming cursor."""
        from components.cross import Cross
        from components.heart import Heart
        from components.roadmap import WaypointRoadmap

        self.solids = [self.collision_map, self.man, *self.bots]
        self.collision_map.array = make_collision_array(self.collision_map.image)
        if config.BOTS_ENABLED and config.USE_WAYPOINT_ROADMAP:
            self.roadmap = WaypointRoadmap()
            self.roadmap.build(self.collision_map)
        else:
            self.roadmap = None

        self.hearts = [Heart("heart.png", "heartempty.png") for _ in range(NUM_HEARTS)]

        self.cursor = Cross("cross.png")
        self.cursor.parent = self.man

    def _setup_draw_list(self) -> None:
        """Assemble self.draw_list in back-to-front rendering order."""
        self.draw_list = [self.visual_map, *self.hearts]
        self.draw_list.extend(self.man.sprites_to_draw())
        for bot in self.bots:
            self.draw_list.extend(
                bot.sprites_to_draw(include_hook=config.BOT_USE_PHYSICS)
            )
        self.draw_list.append(self.cursor)

    def _setup_update_list(self) -> None:
        """Assemble self.update_list in physics update order (parents before children)."""
        self.update_list = list(self.man.sprites_to_update())
        for bot in self.bots:
            self.update_list.extend(
                bot.sprites_to_update(include_hook=config.BOT_USE_PHYSICS)
            )
        self.update_list.extend([self.visual_map, *self.hearts, self.cursor])

    def _spawn_entities(self) -> None:
        """Place local players, bots, and health pickups at valid empty positions on the map."""
        for item in self.man_and_bots:
            item.spawn_pos.update(self.visual_map.find_empty_position())
            item.pos.update(item.spawn_pos)
            item._flag.pos.update(item.spawn_pos)

        for heart_piece in self.hearts:
            heart_piece.pos.update(self.visual_map.find_empty_position())

    def update(self, dt: float) -> None:
        """Advance all sprites in physics update order by dt seconds and process local damage."""
        for sprite in self.update_list:
            sprite.update(dt)
        for item in list(self.list_of_deaths):
            target, killer = item[0], item[1]
            if target in self.man_and_bots:
                target.take_damage(killer)
            self.list_of_deaths.remove(item)

    def register_opponent(self, player_name: str) -> OtherPlayer:
        """Create an opponent on the main thread and add its sprites to solids, draw, and update lists."""
        from components.other_player import OtherPlayer

        opponent = OtherPlayer("man.png")
        opponent.setup_equipment()
        opponent.name = player_name
        opponent.last.scale = opponent.scale
        opponent.reset_update_timer()
        self.potential_opponents.append(opponent)
        self.players.append(opponent)
        self.solids.append(
            opponent
        )  # want this first;want test for movable object to hook onto to hook the person before the gun and bullet if possible
        opponent.reset_default_weapon()  # redundant fixme

        self.draw_list.extend(opponent.sprites_to_draw())
        self.update_list.extend(opponent.sprites_to_update())
        return opponent

    def unregister_opponent(self, opponent: OtherPlayer) -> None:
        """Remove a disconnected opponent and its sprites from solids, draw, and update lists."""
        opponent.name = None
        if opponent in self.potential_opponents:
            self.potential_opponents.remove(opponent)
        if opponent in self.players:
            self.players.remove(opponent)
        if opponent in self.solids:
            self.solids.remove(opponent)

        for sprite in opponent.sprites_to_draw():
            if sprite in self.draw_list:
                self.draw_list.remove(sprite)
        if opponent.clone is not None:
            for sprite in (opponent.clone, opponent.clone.hook):
                if sprite in self.draw_list:
                    self.draw_list.remove(sprite)
            if opponent.clone in self.clones:
                self.clones.remove(opponent.clone)
        for sprite in opponent.sprites_to_update():
            if sprite in self.update_list:
                self.update_list.remove(sprite)

    def solid_at(self, real_pos: Vector2, ignore: Base | None = None) -> Base | None:
        """Return the hit solid if the world position hits terrain (per-pixel) or an unrelated player (circle), else None."""
        for item in self.solids:
            if ignore is not None and objects_are_related(item, ignore, self):
                continue

            if item is self.collision_map:
                w = item.width()
                h = item.height()
                dx = real_pos.x - (item.pos.x - w / 2)
                dy = real_pos.y - (item.pos.y - h / 2)
                if not (0 <= dx < w and 0 <= dy < h):
                    continue

                # Convert world-space offset within item bounds into source image pixel coordinates
                imagex = int((item.orig_size.x / w) * dx)
                imagey = int((item.orig_size.y / h) * dy)

                if collision_pixel_is_solid(item, imagex, imagey):
                    return item
            else:
                radius = item.width() / 2
                if real_pos.distance_squared_to(item.pos) <= radius * radius:
                    return item
        return None


world = World()
