from __future__ import annotations

from typing import Any

from pygame.sprite import RenderClear


# This class keeps an ordered list of sprites in addition to the dict,
# so we can draw in the order the sprites were added.
class OrderedRenderUpdates(RenderClear):
    def __init__(self, group: Any = ()) -> None:
        self.spritelist: list[Any] = []
        RenderClear.__init__(self, group)

    # Some quick benchmarks show that [:] is the fastest way to get a
    # shallow copy of a list.
    def sprites(self) -> list[Any]:
        return self.spritelist[:]

    # This is kind of a wart -- the actual RenderUpdates class doesn't
    # use add_internal in its add method, so just overriding
    # add_internal won't work.
    def add(self, sprite: Any) -> None:
        if hasattr(sprite, "_spritegroup"):
            for sprite in sprite.sprites():
                if sprite not in self.spritedict:
                    self.add_internal(sprite)
                    sprite.add_internal(self)
        else:
            try:
                len(sprite)
            except (TypeError, AttributeError):
                if sprite not in self.spritedict:
                    self.add_internal(sprite)
                    sprite.add_internal(self)
            else:
                for sprite in sprite:
                    if sprite not in self.spritedict:
                        self.add_internal(sprite)
                        sprite.add_internal(self)

    def add_internal(self, sprite: Any) -> None:
        RenderClear.add_internal(self, sprite)
        self.spritelist.append(sprite)

    def remove_internal(self, sprite: Any) -> None:
        RenderClear.remove_internal(self, sprite)
        self.spritelist.remove(sprite)

    def draw(self, surface: Any) -> list[Any]:
        spritelist = self.spritelist
        spritedict = self.spritedict
        surface_blit = surface.blit
        dirty = self.lostsprites
        self.lostsprites = []
        dirty_append = dirty.append
        for s in spritelist:
            r = spritedict[s]
            newrect = surface_blit(s.image, s.rect)
            # newrect = surfaceblit(s.image_subpixel.at(s.rect.center), (s.rect.center))
            if r == 0:
                dirty_append(newrect)
            else:
                if newrect.colliderect(r):
                    dirty_append(newrect.union(r))
                else:
                    dirty_append(newrect)
            spritedict[s] = newrect
        return dirty
