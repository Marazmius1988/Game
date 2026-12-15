"""Tile maps loaded from data/maps/*.json."""

from __future__ import annotations

import json
from pathlib import Path

import pygame

from game import config

# Gothic Barovia palette
TILE_COLORS = {
    0: (48, 44, 42),   # road
    1: (36, 40, 34),   # mud / earth
    2: (28, 26, 32),   # building
    3: (70, 78, 88),   # fog edge
    4: (40, 42, 38),   # grave / cemetery
}

SOLID_TILES = {2, 3}


class TileMap:
    def __init__(
        self,
        width: int,
        height: int,
        tiles: list[list[int]] | None = None,
        *,
        map_id: str = "",
        name: str = "",
        spawns: dict | None = None,
        pois: list | None = None,
    ) -> None:
        self.map_id = map_id
        self.name = name
        self.width = width
        self.height = height
        self.tiles = tiles or [[1 for _ in range(width)] for _ in range(height)]
        self.spawns = spawns or {}
        self.pois = pois or []

    @classmethod
    def from_json(cls, path: Path) -> "TileMap":
        with path.open(encoding="utf-8") as fh:
            data = json.load(fh)
        tiles = data["tiles"]
        height = len(tiles)
        width = len(tiles[0]) if tiles else int(data.get("width", 0))
        return cls(
            width=width,
            height=height,
            tiles=tiles,
            map_id=data.get("id", path.stem),
            name=data.get("name", path.stem),
            spawns=data.get("spawns", {}),
            pois=data.get("pois", []),
        )

    @classmethod
    def load(cls, map_id: str) -> "TileMap":
        path = config.DATA_DIR / "maps" / f"{map_id}.json"
        if not path.exists():
            raise FileNotFoundError(f"Map not found: {path}")
        return cls.from_json(path)

    @classmethod
    def placeholder(cls) -> "TileMap":
        return cls.load("village_barovia")

    def blocks(self, tile_x: int, tile_y: int) -> bool:
        if tile_x < 0 or tile_y < 0 or tile_x >= self.width or tile_y >= self.height:
            return True
        return self.tiles[tile_y][tile_x] in SOLID_TILES

    def player_spawn_pixels(self) -> tuple[float, float]:
        spawn = self.spawns.get("player", {"x": self.width // 2, "y": self.height // 2})
        return (
            float(spawn["x"] * config.TILE_SIZE + config.TILE_SIZE / 2),
            float(spawn["y"] * config.TILE_SIZE + config.TILE_SIZE / 2),
        )

    def draw(self, surface: pygame.Surface, camera_x: float = 0.0, camera_y: float = 0.0) -> None:
        for y, row in enumerate(self.tiles):
            for x, tile in enumerate(row):
                color = TILE_COLORS.get(tile, (30, 30, 30))
                rect = pygame.Rect(
                    int(x * config.TILE_SIZE - camera_x),
                    int(y * config.TILE_SIZE - camera_y),
                    config.TILE_SIZE - 1,
                    config.TILE_SIZE - 1,
                )
                if rect.right < 0 or rect.bottom < 0:
                    continue
                if rect.left > surface.get_width() or rect.top > surface.get_height():
                    continue
                pygame.draw.rect(surface, color, rect)
                if tile == 3:
                    pygame.draw.rect(surface, (120, 130, 140), rect, 1)
