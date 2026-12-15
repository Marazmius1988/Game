"""Player avatar on the overworld."""

from __future__ import annotations

import pygame

from game import config
from game.characters.stats import CharacterSheet
from game.entities.entity import Entity
from game.world.map import TileMap


class Player(Entity):
    def __init__(self, x: float, y: float, sheet: CharacterSheet | None = None) -> None:
        self.sheet = sheet or CharacterSheet(name="Hero")
        super().__init__(x, y, color=self.sheet.color)
        self.speed = config.PLAYER_SPEED

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper, tilemap: TileMap | None = None) -> None:
        dx = dy = 0.0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx += 1
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy += 1
        if not (dx or dy):
            return
        length = (dx * dx + dy * dy) ** 0.5
        nx = self.x + (dx / length) * self.speed * dt
        ny = self.y + (dy / length) * self.speed * dt
        if tilemap is None:
            self.x, self.y = nx, ny
            return
        # Axis-separated collision against solid tiles / fog edge
        if not self._blocked(tilemap, nx, self.y):
            self.x = nx
        if not self._blocked(tilemap, self.x, ny):
            self.y = ny

    def _blocked(self, tilemap: TileMap, x: float, y: float) -> bool:
        # Sample player footprint corners
        half_w = self.w * 0.35
        half_h = self.h * 0.35
        points = (
            (x - half_w, y - half_h),
            (x + half_w, y - half_h),
            (x - half_w, y + half_h),
            (x + half_w, y + half_h),
        )
        for px, py in points:
            tx = int(px // config.TILE_SIZE)
            ty = int(py // config.TILE_SIZE)
            if tilemap.blocks(tx, ty):
                return True
        return False
