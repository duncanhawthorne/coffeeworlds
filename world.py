from __future__ import annotations

import pygame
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
        self._warmup()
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
            self.visual_map.original = self.visual_map.original.convert()
        self.collision_map = Ground(f"map{scene}back.png")

        # Both maps share the same world-space width (4800px; 6400px for map2) so collision and visuals align 1:1
        self.collision_map.scale = config.MAP_SCALE
        self.visual_map.scale = config.MAP_SCALE

    def _setup_players(self) -> None:
        """Create the local player, optional bots, and pre-allocated opponent pool with equipment."""
        import network
        from components.bot import Bot
        from components.man import Man
        from components.other_player import OtherPlayer
        from input_handler import input_state

        self.man = Man("man.png")
        input_state.focused = self.man
        self.man.name = network.name

        # bots_enabled = input("Bots on (experimental)? (y/N)  ")
        bots_enabled = "n"
        if bots_enabled == "y":  # ie bots turned on
            all_bots = [Bot("man.png") for _ in range(config.NUM_BOTS)]
            for bot, suffix in zip(all_bots, ["-", "1", "2", "3"]):
                bot.scale = config.DEFAULT_BOT_SCALE
                bot.name = f"{network.name}bot{suffix}"
            self.bots = [all_bots[0]]
        else:
            self.bots = []
        self.man_and_bots = [self.man, *self.bots]

        # Pre-allocate opponent slots on the main thread so their Pygame surfaces are
        # loaded safely before the background network thread activates them on join.
        if network.is_server_connected():
            self.potential_opponents = [
                OtherPlayer("man.png") for _ in range(config.NUM_OPPONENTS)
            ]
        else:
            self.potential_opponents = []
        self.players = [*self.man_and_bots, *self.potential_opponents]

        for player in self.players:
            player.setup_equipment()

    def _setup_world_objects(self) -> None:
        """Build collision arrays for solid surfaces and create health pickups and the aiming cursor."""
        from components.cross import Cross
        from components.heart import Heart

        self.solids = [self.collision_map, self.man, *self.bots]
        for solid in self.solids:
            solid.array = make_collision_array(solid.image)

        self.hearts = [Heart("heart.png", "heartempty.png") for _ in range(NUM_HEARTS)]

        self.cursor = Cross("cross.png")
        self.cursor.parent = self.man

    def _setup_draw_list(self) -> None:
        """Assemble self.draw_list in back-to-front rendering order."""
        self.draw_list = [self.visual_map, *self.hearts]
        self.draw_list.extend(self.man.sprites_to_draw())
        for bot in self.bots:
            self.draw_list.extend(bot.sprites_to_draw(include_hook=False))
        self.draw_list.append(self.cursor)

    def _setup_update_list(self) -> None:
        """Assemble self.update_list in physics update order (map first, then parents before children)."""
        self.update_list = [self.collision_map]
        self.update_list.extend(self.man.sprites_to_update())
        for bot in self.bots:
            self.update_list.extend(bot.sprites_to_update(include_hook=False))
        self.update_list.extend([self.visual_map, *self.hearts, self.cursor])

    def _warmup(self) -> None:
        """Run an initial camera/update/render pass so world.collision_map.rect is scaled and centered."""
        from input_handler import input_state

        # world.collision_map.rect starts unscaled from load_image(), so initialize
        # camera_center and run update_list (which scales and centers
        # world.collision_map.rect) before find_empty_position() tests against the real map.
        input_state.mouse_pos.update(
            display.window_to_canvas_pos(pygame.mouse.get_pos())
        )
        display.update_camera()

        # Temporary position for the warm-up pass (overwritten by _spawn_entities())
        self.man.spawn_pos.update(self.visual_map.find_empty_position())
        self.man.pos.update(self.man.spawn_pos)
        display.update_camera()

        for _ in range(2):
            for sprite in self.update_list:
                sprite.update()
                sprite.render()
        # Now that world.collision_map.rect is scaled and positioned, can place entities in real empty spots

    def _spawn_entities(self) -> None:
        """Place local players, bots, and health pickups at valid empty positions on the map."""
        for item in self.man_and_bots:
            item.spawn_pos.update(self.visual_map.find_empty_position())
            item.pos.update(item.spawn_pos)

        for heart_piece in self.hearts:
            heart_piece.pos.update(self.visual_map.find_empty_position())

    def update(self) -> None:
        """Advance all sprites in physics update order by one tick."""
        for sprite in self.update_list:
            sprite.update()

    def register_opponent(self, opponent: OtherPlayer, player_name: str) -> None:
        """Activate a pre-allocated opponent and add its sprites to solids, draw, and update lists."""
        opponent.name = player_name
        opponent.last.scale = opponent.scale
        opponent.reset_update_timer()
        self.solids.append(
            opponent
        )  # want this first;want test for movable object to hook onto to hook the person before the gun and bullet if possible
        opponent.array = make_collision_array(
            opponent.image
        )  # could move to where opponent created
        opponent.reset_default_weapon()  # redundant fixme

        self.draw_list.extend(opponent.sprites_to_draw())
        self.update_list.extend(opponent.sprites_to_update())

    def unregister_opponent(self, opponent: OtherPlayer) -> None:
        """Deactivate a disconnected opponent and remove its sprites from solids, draw, and update lists."""
        opponent.name = 0
        self.solids.remove(opponent)

        for sprite in opponent.sprites_to_draw():
            self.draw_list.remove(sprite)
        for sprite in opponent.sprites_to_update():
            self.update_list.remove(sprite)

    def solid_at(
        self, real_pos: Vector2, ignore: Base | None = None
    ) -> Base | None:
        """Return the hit solid if the world position hits a solid pixel on any unrelated solid, else None."""
        screen_pos = display.scr_pos(real_pos)
        x = int(screen_pos.x)
        y = int(screen_pos.y)
        for item in self.solids:
            # TODO: for speed, only run per-pixel checks on world.collision_map and use rect collision for players
            if (
                ignore is not None and objects_are_related(item, ignore, self)
            ) or not item.rect.collidepoint(x, y):
                continue

            # Convert screen offset within item.rect into source image pixel coordinates
            imagex = int((item.orig_size.x / item.width()) * (x - item.rect.left))
            imagey = int((item.orig_size.y / item.height()) * (y - item.rect.top))

            if collision_pixel_is_solid(item, imagex, imagey):
                return item
        return None


world = World()
