"""Tile maps with textured ground, trees, fog, and named buildings."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pygame

from game import config
from game.gfx.buildings import building_surface
from game.gfx.fonts import get_font
from game.gfx.tiles import TILE_KIND, ground_tile, tree_sprite

# Collision: fog, trees, and building footprints
SOLID_TILES = {3, 5}

LABEL_TYPES = {
    "tavern",
    "church",
    "mansion",
    "cemetery",
    "shop",
    "mad_mary",
    "zombie_house",
    "death_house",
}


@dataclass(frozen=True)
class MapNpc:
    id: str
    name: str
    x: int
    y: int
    examine: str = ""

    def near(self, tx: int, ty: int, radius: int = 1) -> bool:
        return abs(self.x - tx) + abs(self.y - ty) <= radius


@dataclass(frozen=True)
class Building:
    id: str
    type: str
    name: str
    x: int
    y: int
    w: int
    h: int
    chapter_area: str = ""
    interactive: bool = True
    tags: tuple[str, ...] = field(default_factory=tuple)
    interact_hint: str = ""
    interior_id: str = ""

    def contains(self, tx: int, ty: int) -> bool:
        return self.x <= tx < self.x + self.w and self.y <= ty < self.y + self.h

    def near(self, tx: int, ty: int, radius: int = 1) -> bool:
        return (
            self.x - radius <= tx <= self.x + self.w - 1 + radius
            and self.y - radius <= ty <= self.y + self.h - 1 + radius
        )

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
        npcs: list[MapNpc] | None = None,
    ) -> None:
        self.map_id = map_id
        self.name = name
        self.width = width
        self.height = height
        self.tiles = tiles or [[1 for _ in range(width)] for _ in range(height)]
        self.spawns = spawns or {}
        self.pois = pois or []
        self.buildings = buildings or []
        self.npcs = npcs or []
        self._building_block = self._build_block_mask()
        self._baked: pygame.Surface | None = None
        self.tile_size = config.TILE_SIZE
        self._pixel_w = self.width * self.tile_size
        self._pixel_h = self.height * self.tile_size

    def _build_block_mask(self) -> set[tuple[int, int]]:
        blocked: set[tuple[int, int]] = set()
        for b in self.buildings:
            if b.type == "cemetery":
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
                chapter_area=str(item.get("chapter_area", "")),
                interactive=bool(item.get("interactive", True)),
                tags=tuple(item.get("tags", [])),
                interact_hint=str(item.get("interact_hint", "")),
                interior_id=str(item.get("interior_id") or item["id"]),
            )
            for item in data.get("buildings", [])
        ]
        npcs = [
            MapNpc(
                id=item["id"],
                name=item["name"],
                x=int(item["x"]),
                y=int(item["y"]),
                examine=str(item.get("examine", "")),
            )
            for item in data.get("npcs", [])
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
            npcs=npcs,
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

    def building_at(self, tx: int, ty: int, *, interactive_only: bool = False) -> Building | None:
        # Prefer smallest / most specific footprint if overlap (shouldn't happen)
        matches = [b for b in self.buildings if b.near(tx, ty, radius=1)]
        if interactive_only:
            matches = [b for b in matches if b.interactive]
        if not matches:
            return None
        matches.sort(key=lambda b: b.w * b.h)
        return matches[0]

    def npc_at(self, tx: int, ty: int, radius: int = 1) -> MapNpc | None:
        best = None
        best_d = 99
        for npc in self.npcs:
            d = abs(npc.x - tx) + abs(npc.y - ty)
            if d <= radius and d < best_d:
                best = npc
                best_d = d
        return best

    def update(self, dt: float) -> None:
        return

    def ensure_baked(self) -> pygame.Surface:
        if self._baked is not None:
            return self._baked
        ts = config.TILE_SIZE
        baked = pygame.Surface((self._pixel_w, self._pixel_h))
        baked.fill((18, 16, 20))

        for y, row in enumerate(self.tiles):
            for x, tile in enumerate(row):
                kind = TILE_KIND.get(tile, "grass")
                dest = (x * ts, y * ts)
                if tile == 5:
                    baked.blit(ground_tile("grass", x, y), dest)
                    baked.blit(tree_sprite((x * 13 + y * 7) % 4), dest)
                else:
                    baked.blit(ground_tile(kind, x, y), dest)

        font = get_font("consolas", 12)
        for building in self.buildings:
            sprite = building_surface(building.type, building.w, building.h)
            rect = building.pixel_rect()
            baked.blit(sprite, rect.topleft)
            if building.type in LABEL_TYPES:
                short = building.name if len(building.name) <= 28 else building.name[:27] + "…"
                label = font.render(short, True, (230, 220, 200))
                bg = pygame.Surface((label.get_width() + 8, label.get_height() + 4), pygame.SRCALPHA)
                bg.fill((10, 10, 14, 160))
                lx = rect.centerx - bg.get_width() // 2
                ly = rect.top - 4
                if ly < 0:
                    ly = rect.bottom + 2
                baked.blit(bg, (lx, ly))
                baked.blit(label, (lx + 4, ly + 2))

        from game.gfx.character_sprites import blit_character

        npc_font = get_font("consolas", 11)
        for npc in self.npcs:
            px, py = npc.x * ts, npc.y * ts
            drawn = blit_character(
                baked,
                npc.id,
                (px + ts // 2, py + ts - 2),
                scale=2,
                facing_right=True,
                anchor="midbottom",
            )
            if not drawn:
                pygame.draw.rect(baked, (90, 150, 200), (px + 8, py + 6, 16, 22))
                pygame.draw.circle(baked, (230, 200, 170), (px + 16, py + 8), 5)
            label = npc_font.render(npc.name[:16], True, (235, 230, 220))
            baked.blit(label, (px - 4, py - 10))

        self._baked = baked.convert()
        return self._baked

    def draw(self, surface: pygame.Surface, camera_x: float = 0.0, camera_y: float = 0.0) -> None:
        baked = self.ensure_baked()
        src = pygame.Rect(
            int(camera_x),
            int(camera_y),
            surface.get_width(),
            surface.get_height(),
        )
        src = src.clip(baked.get_rect())
        if src.width <= 0 or src.height <= 0:
            return
        surface.blit(baked, (src.x - int(camera_x), src.y - int(camera_y)), src)
