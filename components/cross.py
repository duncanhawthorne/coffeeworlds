from typing import Any

from pygame import Vector2
from pygame.locals import BLEND_RGB_SUB

from display import display
from input_handler import input_state
from world import world

from .transformable import Transformable


class Cross(Transformable):
    def __init__(
        self, image_path: str | None = None, secondary_image_path: str | None = None
    ) -> None:
        super().__init__(image_path, secondary_image_path)
        self._relative = Vector2(0, 0)
        self._hooked_object: Any = None

    def update(self, dt: float = 0.0) -> None:
        if (
            self is world.man._cross and not self.parent.hook._firing_state
        ):  # fixme, cross should stop being a sprite soon
            self.pos.update(world.man.pos)
        if self is world.cursor:
            self.pos.update(display.real_pos(input_state.mouse_pos))
            self.scale = (
                input_state.focused.scale / 2
            )  # could cause problems with the two threads, due to setting scale somewhere in the middle....(mastersclae type problem)

    def _prepare_redraw_image(self) -> None:
        if self is world.cursor:
            self.image = self.original.copy()
            self.image.fill(
                input_state.focused._color.invert(),
                None,
                BLEND_RGB_SUB,
            )  # awesome, just changes the non transparent colors#
