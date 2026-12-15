"""Procedural ground textures for Barovia maps."""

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


@lru_cache(maxsize=512)
def ground_tile(kind: str, tx: int, ty: int, size: int | None = None) -> pygame.Surface:
    size = size or config.TILE_SIZE
    surf = pygame.Surface((size, size))

    if kind == "road":
        base = (62, 56, 48)
        surf.fill(base)
        for i in range(size):
            for j in range(size):
                h = _hash(tx * size + i, ty * size + j, 11) % 100
                if h < 18:
                    surf.set_at((i, j), _shade(base, -12 if h < 9 else 10))
        # cobble hints
        for cx, cy in ((6, 8), (18, 6), (10, 20), (22, 18), (14, 12)):
            pygame.draw.ellipse(surf, _shade(base, -18), (cx % size, cy % size, 8, 5), 1)
        # center path wear
        pygame.draw.line(surf, _shade(base, 8), (0, size // 2), (size, size // 2), 1)

    elif kind == "grass":
        base = (42, 58, 36)
        surf.fill(base)
        for i in range(0, size, 2):
            for j in range(0, size, 2):
                h = _hash(tx * size + i, ty * size + j, 3) % 100
                if h < 35:
                    c = _shade(base, 14 if h % 2 else -10)
                    surf.set_at((i, j), c)
                    if h < 12:
                        pygame.draw.line(surf, _shade(base, 20), (i, j + 2), (i, j), 1)

    elif kind == "fog":
        base = (88, 96, 104)
        surf.fill(base)
        for i in range(size):
            for j in range(size):
                h = _hash(tx * size + i, ty * size + j, 77) % 100
                if h < 40:
                    surf.set_at((i, j), _shade(base, 18 if h < 20 else -14))
        for k in range(3):
            ox = (_hash(tx, ty, 90 + k) % (size - 10))
            oy = (_hash(ty, tx, 40 + k) % (size - 8))
            pygame.draw.ellipse(surf, _shade(base, 22), (ox, oy, 14, 8), 0)

    elif kind == "grave":
        base = (48, 52, 44)
        surf.fill(base)
        for i in range(size):
            for j in range(size):
                if _hash(tx * size + i, ty * size + j, 5) % 100 < 20:
                    surf.set_at((i, j), _shade(base, -15))
        # moss patches
        pygame.draw.circle(surf, (55, 70, 48), (8, 22), 4)
        pygame.draw.circle(surf, (50, 62, 44), (22, 10), 3)

    else:
        surf.fill((30, 30, 30))

    return surf


@lru_cache(maxsize=256)
def tree_sprite(variant: int = 0, size: int | None = None) -> pygame.Surface:
    size = size or config.TILE_SIZE
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    trunk = (70, 48, 30)
    leaf_dark = (28, 48, 30)
    leaf = (36, 62, 38)
    leaf_lit = (48, 78, 48)
    # trunk
    pygame.draw.rect(surf, trunk, (size // 2 - 2, size - 12, 4, 11))
    # canopy — deadish Barovian pine / oak mix
    if variant % 2 == 0:
        points = [
            (size // 2, 2),
            (size - 4, size - 14),
            (4, size - 14),
        ]
        pygame.draw.polygon(surf, leaf_dark, points)
        pygame.draw.polygon(surf, leaf, [(size // 2, 6), (size - 7, size - 15), (7, size - 15)])
    else:
        pygame.draw.circle(surf, leaf_dark, (size // 2, size // 2 - 2), 11)
        pygame.draw.circle(surf, leaf, (size // 2 - 2, size // 2 - 4), 8)
        pygame.draw.circle(surf, leaf_lit, (size // 2 + 3, size // 2 - 6), 4)
    return surf


TILE_KIND = {
    0: "road",
    1: "grass",
    3: "fog",
    4: "grave",
    5: "tree",  # grass under + tree overlay; solid
}
