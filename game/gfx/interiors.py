"""Bake unique interior architecture per building style."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from game import config
from game.gfx.fonts import get_font

if TYPE_CHECKING:
    from game.world.interior import InteriorMap, InteriorObject


STYLES = {
    "shop": {
        "floor": (78, 62, 48),
        "floor2": (70, 56, 42),
        "wall": (96, 78, 58),
        "wall_edge": (50, 38, 28),
        "carpet": (90, 70, 40),
        "furniture": (60, 42, 28),
        "door": (40, 28, 20),
    },
    "tavern": {
        "floor": (68, 48, 36),
        "floor2": (60, 42, 32),
        "wall": (82, 40, 38),
        "wall_edge": (45, 22, 20),
        "carpet": (100, 50, 45),
        "furniture": (55, 35, 25),
        "door": (35, 22, 18),
    },
    "mad_mary": {
        "floor": (48, 46, 52),
        "floor2": (42, 40, 46),
        "wall": (58, 54, 64),
        "wall_edge": (28, 26, 32),
        "carpet": (50, 40, 48),
        "furniture": (40, 34, 30),
        "door": (30, 26, 24),
    },
    "mansion": {
        "floor": (120, 108, 90),
        "floor2": (110, 98, 82),
        "wall": (150, 140, 128),
        "wall_edge": (90, 80, 70),
        "carpet": (90, 30, 40),
        "furniture": (70, 50, 40),
        "door": (50, 35, 30),
    },
    "church": {
        "floor": (100, 98, 92),
        "floor2": (90, 88, 84),
        "wall": (115, 112, 105),
        "wall_edge": (70, 68, 62),
        "carpet": (70, 40, 45),
        "furniture": (75, 60, 45),
        "door": (45, 40, 35),
    },
    "cemetery": {
        "floor": (52, 56, 46),
        "floor2": (46, 50, 40),
        "wall": (40, 42, 38),
        "wall_edge": (25, 26, 24),
        "carpet": (48, 52, 44),
        "furniture": (110, 110, 105),
        "door": (35, 35, 40),
    },
    "zombie": {
        "floor": (50, 56, 44),
        "floor2": (44, 50, 40),
        "wall": (55, 60, 48),
        "wall_edge": (30, 34, 28),
        "carpet": (48, 54, 42),
        "furniture": (40, 36, 30),
        "door": (28, 30, 24),
    },
    "death_house": {
        "floor": (62, 52, 48),
        "floor2": (54, 46, 42),
        "wall": (72, 58, 56),
        "wall_edge": (36, 28, 28),
        "carpet": (70, 30, 36),
        "furniture": (48, 36, 30),
        "door": (30, 22, 20),
    },
    "death_house_attic": {
        "floor": (70, 60, 48),
        "floor2": (62, 54, 42),
        "wall": (80, 68, 52),
        "wall_edge": (40, 32, 24),
        "carpet": (90, 70, 40),
        "furniture": (55, 42, 28),
        "door": (35, 28, 20),
    },
    "death_house_basement": {
        "floor": (40, 42, 38),
        "floor2": (34, 36, 32),
        "wall": (48, 46, 44),
        "wall_edge": (22, 22, 20),
        "carpet": (50, 28, 28),
        "furniture": (70, 70, 68),
        "door": (28, 26, 24),
    },
}


def _shade(c, d):
    return (max(0, min(255, c[0] + d)), max(0, min(255, c[1] + d)), max(0, min(255, c[2] + d)))


def bake_interior(interior: "InteriorMap") -> pygame.Surface:
    ts = config.TILE_SIZE
    style = STYLES.get(interior.style, STYLES["shop"])
    surf = pygame.Surface((interior.width * ts, interior.height * ts))
    surf.fill(style["wall_edge"])

    for y, row in enumerate(interior.tiles):
        for x, tile in enumerate(row):
            rect = pygame.Rect(x * ts, y * ts, ts, ts)
            if tile == 1:  # wall
                pygame.draw.rect(surf, style["wall"], rect)
                pygame.draw.rect(surf, style["wall_edge"], rect, 1)
                # architectural detail by style
                if interior.style == "church" and y % 2 == 0:
                    pygame.draw.line(surf, style["wall_edge"], (rect.left, rect.centery), (rect.right, rect.centery), 1)
                elif interior.style == "mansion":
                    pygame.draw.line(surf, _shade(style["wall"], 15), (rect.left + 4, rect.top), (rect.left + 4, rect.bottom), 1)
                elif interior.style == "tavern" and (x + y) % 3 == 0:
                    pygame.draw.line(surf, style["wall_edge"], (rect.left, rect.top), (rect.right, rect.bottom), 1)
            elif tile == 2:  # door
                pygame.draw.rect(surf, style["floor"], rect)
                pygame.draw.rect(surf, style["door"], (rect.x + 6, rect.y + 4, ts - 12, ts - 6))
                pygame.draw.circle(surf, (180, 160, 70), (rect.centerx + 4, rect.centery), 2)
            elif tile == 3:  # carpet
                pygame.draw.rect(surf, style["carpet"], rect)
                pygame.draw.rect(surf, _shade(style["carpet"], -20), rect, 1)
            elif tile == 4:  # furniture block
                pygame.draw.rect(surf, style["floor"], rect)
                pygame.draw.rect(surf, style["furniture"], (rect.x + 3, rect.y + 6, ts - 6, ts - 10))
                pygame.draw.rect(surf, style["wall_edge"], (rect.x + 3, rect.y + 6, ts - 6, ts - 10), 1)
            elif tile == 5:  # grave soil
                pygame.draw.rect(surf, style["floor"], rect)
                for i in range(4):
                    pygame.draw.circle(surf, _shade(style["floor"], -10 + i * 3), (rect.x + 6 + i * 5, rect.y + 10 + (i % 2) * 6), 2)
            else:  # floor
                base = style["floor"] if (x + y) % 2 == 0 else style["floor2"]
                pygame.draw.rect(surf, base, rect)
                if interior.style == "shop" and (x * 3 + y) % 7 == 0:
                    pygame.draw.line(surf, _shade(base, -12), (rect.left, rect.bottom - 2), (rect.right, rect.bottom - 2), 1)

    # Static props/npcs/portals only — floor pickups are drawn live so they
    # disappear immediately when taken into inventory.
    font = get_font("consolas", 11)
    for obj in interior.objects:
        if obj.kind == "item":
            continue
        _draw_object(surf, obj, style, ts, font)

    # title plate
    title = get_font("consolas", 14).render(interior.name, True, (230, 220, 200))
    bg = pygame.Surface((title.get_width() + 12, title.get_height() + 6), pygame.SRCALPHA)
    bg.fill((10, 10, 14, 170))
    surf.blit(bg, (8, 8))
    surf.blit(title, (14, 11))
    return surf


def draw_interior_object(
    surf,
    obj: "InteriorObject",
    style,
    ts,
    font,
    *,
    camera_x: float = 0.0,
    camera_y: float = 0.0,
) -> None:
    """Draw one interior object; optional camera for live overlays."""
    _draw_object(surf, obj, style, ts, font, camera_x=camera_x, camera_y=camera_y)


def _draw_object(
    surf,
    obj: "InteriorObject",
    style,
    ts,
    font,
    *,
    camera_x: float = 0.0,
    camera_y: float = 0.0,
) -> None:
    from game.gfx.character_sprites import blit_character

    px, py = obj.x * ts - int(camera_x), obj.y * ts - int(camera_y)
    colors = {
        "npc": (90, 150, 200),
        "item": (210, 180, 70),
        "prop": (140, 120, 100),
        "hazard": (160, 50, 50),
        "portal": (120, 90, 160),
    }
    color = colors.get(obj.kind, (200, 200, 200))
    if obj.kind in {"npc", "hazard"}:
        drawn = blit_character(
            surf,
            obj.id,
            (px + ts // 2, py + ts - 2),
            scale=2,
            facing_right=True,
            anchor="midbottom",
        )
        if not drawn:
            if obj.kind == "hazard":
                pygame.draw.ellipse(surf, color, (px + 4, py + 8, 24, 20))
                pygame.draw.circle(surf, (40, 40, 40), (px + 12, py + 14), 2)
                pygame.draw.circle(surf, (40, 40, 40), (px + 20, py + 14), 2)
            else:
                pygame.draw.rect(surf, color, (px + 8, py + 6, 16, 22))
                pygame.draw.circle(surf, (230, 200, 170), (px + 16, py + 8), 5)
    elif obj.kind == "item":
        pygame.draw.rect(surf, color, (px + 8, py + 10, 16, 12))
        pygame.draw.rect(surf, (40, 30, 20), (px + 8, py + 10, 16, 12), 1)
    else:
        pygame.draw.rect(surf, color, (px + 6, py + 10, 20, 14))

    label = font.render(obj.name[:18], True, (235, 230, 220))
    surf.blit(label, (px - 4, py - 10))
