"""Tile maps with textured ground, trees, fog, and named buildings."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pygame

from game import config
from game.gfx.buildings import building_surface
from game.gfx.tiles import TILE_KIND, ground_tile, tree_sprite

# Collision: fog, trees, and building footprints
SOLID_TILES = {3, 5}


@dataclass(frozen=True)
class Building:
    id: str
    type: str
    name: str
    x: int
    y: int
    w: int
    h: int

    def contains(self, tx: int, ty: int) -> bool:
        return self.x <= tx < self.x + self.w and self.y <= ty < self.y + self.h

    def pixel_rect(self) -> pygame.Rect:
        return pygame.Rect(
            self.x * config.TILE_SIZE,
            self.y * config.TILE_SIZE,
            self.w * config.TILE_SIZE,
            self.h * config.TILE_SIZE,
        )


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
        buildings: list[Building] | None = None,
    ) -> None:
        self.map_id = map_id
        self.name = name
        self.width = width
        self.height = height
        self.tiles = tiles or [[1 for _ in range(width)] for _ in range(height)]
        self.spawns = spawns or {}
        self.pois = pois or []
        self.buildings = buildings or []
        self._building_block = self._build_block_mask()
        self._fog_phase = 0.0

    def _build_block_mask(self) -> set[tuple[int, int]]:
        blocked: set[tuple[int, int]] = set()
        for b in self.buildings:
            if b.type == "cemetery":
                # walkable graves; fence feels open at gate — only block nothing for cemetery plot
                continue
            for ty in range(b.y, b.y + b.h):
                for tx in range(b.x, b.x + b.w):
                    blocked.add((tx, ty))
        return blocked

    @classmethod
    def from_json(cls, path: Path) -> "TileMap":
        with path.open(encoding="utf-8") as fh:
            data = json.load(fh)
        tiles = data["tiles"]
        height = len(tiles)
        width = len(tiles[0]) if tiles else int(data.get("width", 0))
        buildings = [
            Building(
                id=item["id"],
                type=item["type"],
                name=item["name"],
                x=int(item["x"]),
                y=int(item["y"]),
                w=int(item["w"]),
                h=int(item["h"]),
            )
            for item in data.get("buildings", [])
        ]
        return cls(
            width=width,
            height=height,
            tiles=tiles,
            map_id=data.get("id", path.stem),
            name=data.get("name", path.stem),
            spawns=data.get("spawns", {}),
            pois=data.get("pois", []),
            buildings=buildings,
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
        if (tile_x, tile_y) in self._building_block:
            return True
        return self.tiles[tile_y][tile_x] in SOLID_TILES

    def player_spawn_pixels(self) -> tuple[float, float]:
        spawn = self.spawns.get("player", {"x": self.width // 2, "y": self.height // 2})
        return (
            float(spawn["x"] * config.TILE_SIZE + config.TILE_SIZE / 2),
            float(spawn["y"] * config.TILE_SIZE + config.TILE_SIZE / 2),
        )

    def update(self, dt: float) -> None:
        self._fog_phase = (self._fog_phase + dt * 0.35) % 1.0

    def draw(self, surface: pygame.Surface, camera_x: float = 0.0, camera_y: float = 0.0) -> None:
        ts = config.TILE_SIZE
        view = surface.get_rect()

        for y, row in enumerate(self.tiles):
            for x, tile in enumerate(row):
                screen = pygame.Rect(int(x * ts - camera_x), int(y * ts - camera_y), ts, ts)
                if not screen.colliderect(view):
                    continue

                kind = TILE_KIND.get(tile, "grass")
                if tile == 5:
                    # tree sits on grass
                    surface.blit(ground_tile("grass", x, y), screen.topleft)
                    surface.blit(tree_sprite((x * 13 + y * 7) % 4), screen.topleft)
                elif kind == "fog":
                    surface.blit(ground_tile("fog", x, y), screen.topleft)
                else:
                    surface.blit(ground_tile(kind, x, y), screen.topleft)

        # Named buildings (distinct silhouettes)
        for building in self.buildings:
            sprite = building_surface(building.type, building.w, building.h)
            dest = building.pixel_rect().move(int(-camera_x), int(-camera_y))
            if dest.colliderect(view):
                surface.blit(sprite, dest.topleft)
                # small name plate for landmark buildings
                if building.type in {"tavern", "church", "mansion", "cemetery"}:
                    self._draw_label(surface, building.name, dest)

        # Soft drifting fog veil on fog tiles
        self._draw_fog_veil(surface, camera_x, camera_y)

    def _draw_label(self, surface: pygame.Surface, text: str, dest: pygame.Rect) -> None:
        font = pygame.font.SysFont("consolas", 12)
        short = text if len(text) <= 28 else text[:27] + "…"
        label = font.render(short, True, (230, 220, 200))
        bg = pygame.Surface((label.get_width() + 8, label.get_height() + 4), pygame.SRCALPHA)
        bg.fill((10, 10, 14, 160))
        pos = (dest.centerx - bg.get_width() // 2, dest.top - 4)
        if pos[1] < 0:
            pos = (pos[0], dest.bottom + 2)
        surface.blit(bg, pos)
        surface.blit(label, (pos[0] + 4, pos[1] + 2))

    def _draw_fog_veil(self, surface: pygame.Surface, camera_x: float, camera_y: float) -> None:
        ts = config.TILE_SIZE
        veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        phase = int(self._fog_phase * 16)
        for y, row in enumerate(self.tiles):
            for x, tile in enumerate(row):
                if tile != 3:
                    continue
                sx = int(x * ts - camera_x)
                sy = int(y * ts - camera_y)
                alpha = 70 + ((x + y + phase) % 5) * 8
                pygame.draw.rect(veil, (120, 130, 140, min(140, alpha)), (sx, sy, ts, ts))
        surface.blit(veil, (0, 0))
