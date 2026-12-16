"""Bake unique interior architecture per building style."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from game import config
from game.gfx.fonts import get_font
from game.gfx.prop_icons import draw_named_prop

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
    ts = getattr(interior, "tile_size", None) or config.TILE_SIZE
    style = STYLES.get(interior.style, STYLES["shop"])
    surf = pygame.Surface((interior.width * ts, interior.height * ts))
    surf.fill(style["wall_edge"])

    for y, row in enumerate(interior.tiles):
        for x, tile in enumerate(row):
            rect = pygame.Rect(x * ts, y * ts, ts, ts)
            if tile == 1:  # wall
                pygame.draw.rect(surf, style["wall"], rect)
                pygame.draw.rect(surf, style["wall_edge"], rect, max(1, ts // 16))
                # brick / panel detail
                step = max(4, ts // 4)
                for by in range(rect.top + 2, rect.bottom - 2, step):
                    pygame.draw.line(
                        surf,
                        _shade(style["wall"], -12),
                        (rect.left + 2, by),
                        (rect.right - 2, by),
                        1,
                    )
                if interior.style == "church" and y % 2 == 0:
                    pygame.draw.line(
                        surf, style["wall_edge"], (rect.left, rect.centery), (rect.right, rect.centery), 1
                    )
                elif interior.style == "mansion":
                    pygame.draw.line(
                        surf,
                        _shade(style["wall"], 15),
                        (rect.left + ts // 5, rect.top),
                        (rect.left + ts // 5, rect.bottom),
                        1,
                    )
                elif interior.style == "tavern" and (x + y) % 3 == 0:
                    pygame.draw.line(
                        surf, style["wall_edge"], (rect.left, rect.top), (rect.right, rect.bottom), 1
                    )
            elif tile == 2:  # door
                pygame.draw.rect(surf, style["floor"], rect)
                door = pygame.Rect(rect.x + ts // 5, rect.y + ts // 8, ts - (ts * 2) // 5, ts - ts // 5)
                pygame.draw.rect(surf, style["door"], door)
                pygame.draw.rect(surf, style["wall_edge"], door, 1)
                pygame.draw.circle(surf, (180, 160, 70), (door.right - max(3, ts // 10), door.centery), max(2, ts // 14))
                # planks
                pygame.draw.line(surf, _shade(style["door"], 12), (door.left + 3, door.top + 4), (door.left + 3, door.bottom - 4), 1)
                pygame.draw.line(surf, _shade(style["door"], 12), (door.right - 4, door.top + 4), (door.right - 4, door.bottom - 4), 1)
            elif tile == 3:  # carpet
                pygame.draw.rect(surf, style["carpet"], rect)
                pygame.draw.rect(surf, _shade(style["carpet"], -20), rect, 1)
                inset = max(3, ts // 8)
                pygame.draw.rect(
                    surf,
                    _shade(style["carpet"], 18),
                    rect.inflate(-inset * 2, -inset * 2),
                    1,
                )
            elif tile == 4:  # furniture block (table / counter)
                pygame.draw.rect(surf, style["floor"], rect)
                top = pygame.Rect(rect.x + ts // 10, rect.y + ts // 5, ts - ts // 5, ts // 2)
                pygame.draw.rect(surf, style["furniture"], top)
                pygame.draw.rect(surf, style["wall_edge"], top, 1)
                pygame.draw.rect(surf, _shade(style["furniture"], 20), (top.x + 2, top.y + 2, top.w - 4, max(2, ts // 10)))
                # legs
                leg_w = max(2, ts // 12)
                pygame.draw.rect(surf, _shade(style["furniture"], -15), (top.left + 2, top.bottom, leg_w, ts // 5))
                pygame.draw.rect(surf, _shade(style["furniture"], -15), (top.right - leg_w - 2, top.bottom, leg_w, ts // 5))
            elif tile == 5:  # grave soil
                pygame.draw.rect(surf, style["floor"], rect)
                for i in range(max(4, ts // 6)):
                    pygame.draw.circle(
                        surf,
                        _shade(style["floor"], -10 + (i % 4) * 3),
                        (rect.x + 4 + (i * 7) % (ts - 6), rect.y + 6 + (i * 5) % (ts - 8)),
                        max(1, ts // 16),
                    )
            else:  # floor
                base = style["floor"] if (x + y) % 2 == 0 else style["floor2"]
                pygame.draw.rect(surf, base, rect)
                # plank / tile seams
                pygame.draw.line(
                    surf,
                    _shade(base, -10),
                    (rect.left, rect.bottom - 1),
                    (rect.right, rect.bottom - 1),
                    1,
                )
                if (x + y) % 2 == 0:
                    pygame.draw.line(
                        surf,
                        _shade(base, 8),
                        (rect.left + 2, rect.top + ts // 3),
                        (rect.right - 2, rect.top + ts // 3),
                        1,
                    )
                if interior.style == "shop" and (x * 3 + y) % 7 == 0:
                    pygame.draw.line(
                        surf,
                        _shade(base, -12),
                        (rect.left, rect.bottom - 2),
                        (rect.right, rect.bottom - 2),
                        1,
                    )

    # Static props/npcs/portals only — floor pickups are drawn live so they
    # disappear immediately when taken into inventory. No nameplates here
    # (HUD prompt + icons identify objects; baked titles caused overlap).
    font = get_font("consolas", max(11, ts // 4))
    for obj in interior.objects:
        if obj.kind == "item":
            continue
        _draw_object(surf, obj, style, ts, font, show_label=False)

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
    show_label: bool = False,
) -> None:
    """Draw one interior object; optional camera for live overlays."""
    _draw_object(
        surf,
        obj,
        style,
        ts,
        font,
        camera_x=camera_x,
        camera_y=camera_y,
        show_label=show_label,
    )


def _draw_object(
    surf,
    obj: "InteriorObject",
    style,
    ts,
    font,
    *,
    camera_x: float = 0.0,
    camera_y: float = 0.0,
    show_label: bool = False,
) -> None:
    from game.gfx.character_sprites import blit_character

    px, py = obj.x * ts - int(camera_x), obj.y * ts - int(camera_y)
    npc_scale = max(2, min(4, ts // 16))
    # Floor props that stay kind=npc for dialogue (e.g. ritual circle) — never person placeholders
    prop_key = f"{obj.id} {obj.name}".lower()
    if any(w in prop_key for w in ("ритуал", "ritual")):
        draw_named_prop(
            surf,
            name=obj.name,
            obj_id=obj.id,
            kind="prop",
            px=px,
            py=py,
            ts=ts,
        )
    elif obj.kind in {"npc", "hazard"}:
        drawn = blit_character(
            surf,
            obj.id,
            (px + ts // 2, py + ts - 2),
            scale=npc_scale,
            facing_right=True,
            anchor="midbottom",
        )
        if not drawn:
            if obj.kind == "hazard":
                pygame.draw.ellipse(surf, (160, 50, 50), (px + ts // 6, py + ts // 3, ts * 2 // 3, ts // 2))
                pygame.draw.circle(surf, (40, 40, 40), (px + ts // 3, py + ts // 2), max(2, ts // 16))
                pygame.draw.circle(surf, (40, 40, 40), (px + ts * 2 // 3, py + ts // 2), max(2, ts // 16))
            else:
                pygame.draw.rect(surf, (90, 150, 200), (px + ts // 4, py + ts // 5, ts // 2, ts * 2 // 3))
                pygame.draw.circle(surf, (230, 200, 170), (px + ts // 2, py + ts // 4), max(4, ts // 8))
    elif obj.kind in {"item", "prop", "portal"}:
        draw_named_prop(
            surf,
            name=obj.name,
            obj_id=obj.id,
            kind=obj.kind,
            px=px,
            py=py,
            ts=ts,
        )
    else:
        draw_named_prop(
            surf,
            name=obj.name,
            obj_id=obj.id,
            kind=obj.kind,
            px=px,
            py=py,
            ts=ts,
        )

    if show_label:
        label = font.render(obj.name[:16], True, (235, 230, 220))
        bg = pygame.Surface((label.get_width() + 6, label.get_height() + 2), pygame.SRCALPHA)
        bg.fill((8, 8, 12, 180))
        surf.blit(bg, (px + ts // 2 - bg.get_width() // 2, py - bg.get_height() - 2))
        surf.blit(label, (px + ts // 2 - label.get_width() // 2, py - label.get_height() - 1))
