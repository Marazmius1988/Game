"""Procedural ground textures for Barovia maps — high-detail, distinct kinds."""

from __future__ import annotations

from functools import lru_cache

import pygame

from game import config


def _hash(x: int, y: int, salt: int = 0) -> int:
    n = (x * 374761393 + y * 668265263 + salt * 1274126177) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return n


def _shade(color: tuple[int, int, int], delta: int) -> tuple[int, int, int]:
    return (
        max(0, min(255, color[0] + delta)),
        max(0, min(255, color[1] + delta)),
        max(0, min(255, color[2] + delta)),
    )


def _speckle(surf: pygame.Surface, base: tuple[int, int, int], tx: int, ty: int, salt: int, chance: int) -> None:
    size = surf.get_width()
    for i in range(size):
        for j in range(size):
            h = _hash(tx * size + i, ty * size + j, salt) % 100
            if h < chance:
                surf.set_at((i, j), _shade(base, -14 if h % 2 else 12))


@lru_cache(maxsize=512)
def ground_tile(kind: str, tx: int, ty: int, size: int | None = None) -> pygame.Surface:
    size = size or config.TILE_SIZE
    surf = pygame.Surface((size, size))

    if kind == "road":
        base = (68, 60, 50)
        surf.fill(base)
        # cobblestones in a grid, offset every other row
        cw, ch = max(6, size // 5), max(4, size // 6)
        for row, y in enumerate(range(1, size - 1, ch + 1)):
            ox = (cw // 2) if row % 2 else 0
            for x in range(1 - ox, size - 1, cw + 1):
                rx = max(1, min(size - cw - 1, x + ox))
                stone = _shade(base, (_hash(tx + rx, ty + y, 2) % 17) - 8)
                pygame.draw.ellipse(surf, stone, (rx, y, cw, ch))
                pygame.draw.ellipse(surf, _shade(stone, -22), (rx, y, cw, ch), 1)
                # highlight
                pygame.draw.arc(surf, _shade(stone, 18), (rx + 1, y, cw - 2, ch // 2), 0.2, 2.8, 1)
        # muddy center wear
        pygame.draw.line(surf, _shade(base, 10), (0, size // 2), (size, size // 2), 2)
        pygame.draw.line(surf, _shade(base, -8), (0, size // 2 + 2), (size, size // 2 + 2), 1)

    elif kind == "grass":
        base = (38, 54, 32)
        dark = (28, 42, 24)
        lit = (52, 72, 40)
        surf.fill(base)
        for i in range(0, size, 2):
            for j in range(0, size, 2):
                h = _hash(tx * size + i, ty * size + j, 3) % 100
                if h < 45:
                    surf.set_at((i, j), lit if h % 2 else dark)
        # grass blades
        for k in range(size // 2):
            bx = _hash(tx, ty, 20 + k) % (size - 2)
            by = _hash(ty, tx, 40 + k) % (size - 4) + 2
            tall = 3 + (_hash(tx + k, ty, 9) % 4)
            col = lit if k % 3 else dark
            pygame.draw.line(surf, col, (bx, by), (bx - 1 + (k % 3), by - tall), 1)
        # occasional dead leaf / dirt
        if _hash(tx, ty, 99) % 5 == 0:
            pygame.draw.ellipse(surf, (70, 55, 35), (size // 3, size // 2, 5, 3))

    elif kind == "fog":
        base = (78, 86, 96)
        surf.fill(base)
        _speckle(surf, base, tx, ty, 77, 35)
        # layered mist bands
        for k in range(4):
            ox = (_hash(tx, ty, 90 + k) % max(1, size - 16))
            oy = (_hash(ty, tx, 40 + k) % max(1, size - 12))
            w = 12 + (k % 3) * 4
            h = 6 + (k % 2) * 3
            pygame.draw.ellipse(surf, _shade(base, 28 - k * 4), (ox, oy, w, h))
            pygame.draw.ellipse(surf, _shade(base, 14), (ox + 2, oy + 1, w - 4, h - 2))
        # cold blue tint fringe
        pygame.draw.rect(surf, _shade(base, -20), (0, 0, size, size), 1)

    elif kind == "grave":
        base = (46, 50, 42)
        surf.fill(base)
        _speckle(surf, base, tx, ty, 5, 28)
        # soil mounds
        pygame.draw.ellipse(surf, _shade(base, -12), (4, size // 2, size - 8, size // 3))
        pygame.draw.ellipse(surf, _shade(base, 8), (8, size // 2 + 2, size // 2, size // 5))
        # moss clumps
        pygame.draw.circle(surf, (55, 72, 48), (8, size - 8), 4)
        pygame.draw.circle(surf, (48, 64, 42), (size - 9, 9), 3)
        pygame.draw.circle(surf, (60, 78, 50), (size // 2, size - 6), 2)
        # bone / pebble flecks
        for k in range(3):
            px = 4 + (_hash(tx, ty, 60 + k) % (size - 8))
            py = 4 + (_hash(ty, tx, 70 + k) % (size - 8))
            pygame.draw.rect(surf, (150, 145, 130), (px, py, 2, 1))

    else:
        surf.fill((30, 30, 30))

    return surf


@lru_cache(maxsize=256)
def tree_sprite(variant: int = 0, size: int | None = None) -> pygame.Surface:
    size = size or config.TILE_SIZE
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    trunk = (72, 50, 32)
    bark = (50, 34, 22)
    leaf_dark = (22, 42, 26)
    leaf = (34, 58, 34)
    leaf_lit = (50, 78, 46)
    dead = (70, 62, 48)

    # trunk with bark lines
    pygame.draw.rect(surf, trunk, (size // 2 - 3, size - 14, 6, 13))
    pygame.draw.line(surf, bark, (size // 2 - 1, size - 13), (size // 2 - 1, size - 2), 1)
    pygame.draw.line(surf, bark, (size // 2 + 1, size - 12), (size // 2 + 1, size - 3), 1)

    if variant % 3 == 0:
        # Barovian pine — layered triangles
        layers = [
            (leaf_dark, 2, size - 14, size - 4),
            (leaf, 5, size - 16, size - 8),
            (leaf_lit, 8, size - 14, size - 12),
        ]
        for col, top, bot_y, half in layers:
            pygame.draw.polygon(
                surf,
                col,
                [(size // 2, top), (size // 2 + half, bot_y), (size // 2 - half, bot_y)],
            )
    elif variant % 3 == 1:
        # oak canopy
        pygame.draw.circle(surf, leaf_dark, (size // 2, size // 2 - 2), 12)
        pygame.draw.circle(surf, leaf, (size // 2 - 3, size // 2 - 4), 9)
        pygame.draw.circle(surf, leaf_lit, (size // 2 + 4, size // 2 - 6), 5)
        pygame.draw.circle(surf, leaf_dark, (size // 2 + 2, size // 2 + 2), 6)
        # hanging moss
        pygame.draw.line(surf, (60, 80, 50), (size // 2 - 6, size // 2 + 4), (size // 2 - 6, size // 2 + 10), 1)
        pygame.draw.line(surf, (60, 80, 50), (size // 2 + 5, size // 2 + 3), (size // 2 + 5, size // 2 + 9), 1)
    else:
        # dead / leafless
        pygame.draw.line(surf, dead, (size // 2, 4), (size // 2, size - 14), 2)
        pygame.draw.line(surf, dead, (size // 2, 10), (size // 2 - 8, 4), 2)
        pygame.draw.line(surf, dead, (size // 2, 12), (size // 2 + 9, 5), 2)
        pygame.draw.line(surf, dead, (size // 2, 16), (size // 2 - 6, 12), 1)
        pygame.draw.line(surf, dead, (size // 2, 16), (size // 2 + 7, 11), 1)
        pygame.draw.circle(surf, leaf_dark, (size // 2 - 4, 14), 3)
    return surf


TILE_KIND = {
    0: "road",
    1: "grass",
    3: "fog",
    4: "grave",
    5: "tree",  # grass under + tree overlay; solid
}
