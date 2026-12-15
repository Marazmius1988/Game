"""Simple tile map stub. Later: load from data/maps/*.json."""

from __future__ import annotations

import pygame

from game import config


class TileMap:
    def __init__(self, width: int, height: int, tiles: list[list[int]] | None = None) -> None:
        self.width = width
        self.height = height
        self.tiles = tiles or [[0 for _ in range(width)] for _ in range(height)]

    @classmethod
    def placeholder(cls) -> "TileMap":
        w, h = 40, 22
        tiles = [[1 if (x + y) % 7 == 0 else 0 for x in range(w)] for y in range(h)]
        return cls(w, h, tiles)

    def draw(self, surface: pygame.Surface) -> None:
        for y, row in enumerate(self.tiles):
            for x, tile in enumerate(row):
                color = (45, 70, 50) if tile == 0 else (55, 85, 60)
                rect = pygame.Rect(
                    x * config.TILE_SIZE,
                    y * config.TILE_SIZE,
                    config.TILE_SIZE - 1,
                    config.TILE_SIZE - 1,
                )
                pygame.draw.rect(surface, color, rect)
