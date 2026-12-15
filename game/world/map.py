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

        # NPCs are drawn live in draw() so nameplates can de-overlap and
        # clustered characters can be visually spaced without baking fights.

        self._baked = baked.convert()
        return self._baked

    def _npc_visual_offsets(self) -> dict[str, tuple[float, float]]:
        """Spread NPCs that share / neighbour a tile so sprites don't stack."""
        ts = self.tile_size
        offsets: dict[str, tuple[float, float]] = {n.id: (0.0, 0.0) for n in self.npcs}
        remaining = list(self.npcs)
        while remaining:
            seed = remaining.pop(0)
            group = [seed]
            changed = True
            while changed:
                changed = False
                for other in list(remaining):
                    if any(abs(other.x - g.x) + abs(other.y - g.y) <= 1 for g in group):
                        group.append(other)
                        remaining.remove(other)
                        changed = True
            if len(group) < 2:
                continue
            group.sort(key=lambda n: (n.x, n.y, n.id))
            n = len(group)
            for i, npc in enumerate(group):
                spread = (i - (n - 1) / 2.0) * (ts * 0.55)
                offsets[npc.id] = (spread, -abs(i - (n - 1) / 2.0) * 2.0)
        return offsets

    def draw(self, surface: pygame.Surface, camera_x: float = 0.0, camera_y: float = 0.0) -> None:
        from game.gfx.character_sprites import blit_character
        from game.gfx.nameplates import Nameplate, draw_nameplates

        baked = self.ensure_baked()
        # Negative camera centers maps smaller than the window (letterbox gutters).
        surface.blit(baked, (-int(camera_x), -int(camera_y)))

        ts = self.tile_size
        offsets = self._npc_visual_offsets()
        plates: list[Nameplate] = []
        for npc in self.npcs:
            dx, dy = offsets.get(npc.id, (0.0, 0.0))
            px = npc.x * ts + dx
            py = npc.y * ts + dy
            feet = (px + ts / 2, py + ts - 2)
            drawn = blit_character(
                surface,
                npc.id,
                (int(feet[0] - camera_x), int(feet[1] - camera_y)),
                scale=2,
                facing_right=True,
                anchor="midbottom",
            )
            if not drawn:
                sx = int(px + 8 - camera_x)
                sy = int(py + 6 - camera_y)
                pygame.draw.rect(surface, (90, 150, 200), (sx, sy, 16, 22))
                pygame.draw.circle(surface, (230, 200, 170), (sx + 8, sy + 2), 5)
            # Nameplate anchor just above the head
            plates.append(
                Nameplate(
                    text=npc.name,
                    anchor_x=feet[0],
                    anchor_y=py + 4,
                )
            )
        draw_nameplates(surface, plates, camera_x=camera_x, camera_y=camera_y)
