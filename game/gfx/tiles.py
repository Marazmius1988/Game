"""Procedural 32×32 Barovian ground textures — grass tufts, cobbles, fog, graves."""

from __future__ import annotations

from functools import lru_cache

import pygame

from game import config
from game.gfx import pixel_art as pa


def _hash(x: int, y: int, salt: int = 0) -> int:
    n = (x * 374761393 + y * 668265263 + salt * 1274126177) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return n


@lru_cache(maxsize=512)
def ground_tile(kind: str, tx: int, ty: int, size: int | None = None) -> pygame.Surface:
    size = size or config.TILE_SIZE
    # Art at 32 then NN-scale if needed
    art = _paint(kind, tx, ty, 32)
    if size == 32:
        return art
    return pygame.transform.scale(art, (size, size))


def _paint(kind: str, tx: int, ty: int, size: int) -> pygame.Surface:
    surf = pygame.Surface((size, size))
    if kind == "road":
        _road(surf, tx, ty, size)
    elif kind == "grass":
        _grass(surf, tx, ty, size)
    elif kind == "fog":
        _fog(surf, tx, ty, size)
    elif kind == "grave":
        _grave(surf, tx, ty, size)
    else:
        surf.fill(pa.PALETTE["void"])
    return surf


def _road(surf: pygame.Surface, tx: int, ty: int, size: int) -> None:
    base = pa.PALETTE["cobble"]
    surf.fill(base)
    cw, ch = 7, 5
    for row, y in enumerate(range(1, size - 1, ch + 1)):
        ox = (cw // 2) if row % 2 else 0
        for x in range(1 - ox, size - 1, cw + 1):
            rx = max(1, min(size - cw - 1, x + ox))
            stone = pa.shade(base, (_hash(tx + rx, ty + y, 2) % 17) - 8)
            pygame.draw.ellipse(surf, stone, (rx, y, cw, ch))
            pygame.draw.ellipse(surf, pa.shade(stone, -22), (rx, y, cw, ch), 1)
            pygame.draw.arc(surf, pa.shade(stone, 18), (rx + 1, y, cw - 2, max(2, ch // 2)), 0.2, 2.8, 1)
            # crack
            if _hash(tx + rx, ty + y, 9) % 7 == 0:
                pygame.draw.line(
                    surf,
                    pa.PALETTE["slate_deep"],
                    (rx + 1, y + ch // 2),
                    (rx + cw - 2, y + ch // 2 + 1),
                    1,
                )
    # wet center channel
    pygame.draw.line(surf, pa.shade(base, 12), (0, size // 2), (size, size // 2), 2)
    pygame.draw.line(surf, pa.PALETTE["slate_deep"], (0, size // 2 + 2), (size, size // 2 + 2), 1)
    # edge transition darker
    pygame.draw.rect(surf, pa.shade(base, -18), (0, 0, size, size), 1)


def _grass(surf: pygame.Surface, tx: int, ty: int, size: int) -> None:
    base = pa.PALETTE["moss"]
    dark = pa.PALETTE["moss_deep"]
    lit = pa.PALETTE["moss_lit"]
    surf.fill(base)
    for i in range(0, size, 2):
        for j in range(0, size, 2):
            h = _hash(tx * size + i, ty * size + j, 3) % 100
            if h < 40:
                surf.set_at((i, j), lit if h % 2 else dark)
    for k in range(size // 2 + 4):
        bx = _hash(tx, ty, 20 + k) % (size - 2)
        by = _hash(ty, tx, 40 + k) % (size - 4) + 2
        tall = 3 + (_hash(tx + k, ty, 9) % 5)
        col = lit if k % 3 else dark
        pygame.draw.line(surf, col, (bx, by), (bx - 1 + (k % 3), by - tall), 1)
        # flower
        if k % 11 == 0:
            pygame.draw.circle(surf, pa.PALETTE["wine_lit"], (bx, by - tall), 1)
        elif k % 13 == 0:
            pygame.draw.circle(surf, pa.PALETTE["amber"], (bx, by - tall), 1)


def _fog(surf: pygame.Surface, tx: int, ty: int, size: int) -> None:
    base = pa.PALETTE["slate"]
    surf.fill(base)
    for i in range(size):
        for j in range(size):
            h = _hash(tx * size + i, ty * size + j, 77) % 100
            if h < 35:
                surf.set_at((i, j), pa.shade(base, 18 if h < 18 else -14))
    for k in range(4):
        ox = _hash(tx, ty, 90 + k) % max(1, size - 16)
        oy = _hash(ty, tx, 40 + k) % max(1, size - 12)
        pygame.draw.ellipse(
            surf,
            pa.shade(pa.PALETTE["mist"], 10 - k * 3),
            (ox, oy, 14 + k * 3, 7 + k),
        )
    pygame.draw.rect(surf, pa.PALETTE["navy"], (0, 0, size, size), 1)


def _grave(surf: pygame.Surface, tx: int, ty: int, size: int) -> None:
    base = (46, 50, 42)
    surf.fill(base)
    for i in range(size):
        for j in range(size):
            if _hash(tx * size + i, ty * size + j, 5) % 100 < 22:
                surf.set_at((i, j), pa.shade(base, -15))
    pygame.draw.ellipse(surf, pa.shade(base, -12), (4, size // 2, size - 8, size // 3))
    pygame.draw.circle(surf, pa.PALETTE["moss_lit"], (8, size - 8), 4)
    pygame.draw.circle(surf, pa.PALETTE["moss"], (size - 9, 9), 3)
    # tiny bone flecks
    for k in range(3):
        px = 4 + (_hash(tx, ty, 60 + k) % (size - 8))
        py = 4 + (_hash(ty, tx, 70 + k) % (size - 8))
        pygame.draw.rect(surf, pa.PALETTE["bone"], (px, py, 2, 1))


@lru_cache(maxsize=256)
def tree_sprite(variant: int = 0, size: int | None = None) -> pygame.Surface:
    size = size or config.TILE_SIZE
    art = pa.canvas(32, 32)
    trunk = pa.PALETTE["wood"]
    bark = pa.PALETTE["wood_deep"]
    leaf_dark = pa.PALETTE["moss_deep"]
    leaf = pa.PALETTE["moss"]
    leaf_lit = pa.PALETTE["leaf"]
    dead = pa.PALETTE["plank"]

    pa.fill_rect(art, 14, 18, 5, 13, trunk)
    pa.put(art, 15, 20, bark)
    pa.put(art, 16, 22, bark)

    if variant % 3 == 0:
        for top, bot, half, col in (
            (2, 18, 12, leaf_dark),
            (5, 16, 9, leaf),
            (8, 14, 6, leaf_lit),
        ):
            pygame.draw.polygon(
                art,
                col,
                [(16, top), (16 + half, bot), (16 - half, bot)],
            )
    elif variant % 3 == 1:
        pygame.draw.circle(art, leaf_dark, (16, 14), 12)
        pygame.draw.circle(art, leaf, (13, 12), 9)
        pygame.draw.circle(art, leaf_lit, (20, 10), 5)
        pygame.draw.line(art, pa.PALETTE["moss_lit"], (10, 18), (10, 24), 1)
        pygame.draw.line(art, pa.PALETTE["moss_lit"], (22, 17), (22, 23), 1)
    else:
        pygame.draw.line(art, dead, (16, 4), (16, 18), 2)
        pygame.draw.line(art, dead, (16, 10), (8, 4), 2)
        pygame.draw.line(art, dead, (16, 12), (25, 5), 2)
        pygame.draw.circle(art, leaf_dark, (12, 14), 3)

    art = pa.apply_top_left_highlight(art)
    # Keep exact tile size (no outline grow) so overlays align to the grid.
    if size != 32:
        return pygame.transform.scale(art, (size, size))
    return art


TILE_KIND = {
    0: "road",
    1: "grass",
    3: "fog",
    4: "grave",
    5: "tree",
}
