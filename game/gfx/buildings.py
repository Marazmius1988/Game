"""
Named building sprites for Village of Barovia.

Each type matches the POI name visually (tavern sign/vines, church steeple,
burgomaster mansion, cemetery stones). Drawn top-down-ish footprint with
readable side silhouette details so they read as their function.
"""

from __future__ import annotations

from functools import lru_cache

import pygame

from game import config


def _shade(c: tuple[int, int, int], d: int) -> tuple[int, int, int]:
    return (max(0, min(255, c[0] + d)), max(0, min(255, c[1] + d)), max(0, min(255, c[2] + d)))


@lru_cache(maxsize=32)
def building_surface(building_type: str, tile_w: int, tile_h: int) -> pygame.Surface:
    ts = config.TILE_SIZE
    w, h = tile_w * ts, tile_h * ts
    builders = {
        "tavern": _tavern,
        "church": _church,
        "mansion": _mansion,
        "cottage": _cottage,
        "cemetery": _cemetery_plot,
    }
    fn = builders.get(building_type, _cottage)
    return fn(w, h, ts)


def _tavern(w: int, h: int, ts: int) -> pygame.Surface:
    """Blood of the Vine — warm inn, grape vines, hanging sign, barrels."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    wall = (92, 48, 42)
    timber = (48, 30, 24)
    roof = (70, 28, 32)
    window = (220, 170, 70)
    vine = (48, 90, 42)
    grape = (110, 30, 70)

    # body
    pygame.draw.rect(surf, wall, (4, h // 3, w - 8, h - h // 3 - 2))
    # timber frame
    for x in range(4, w - 4, ts):
        pygame.draw.line(surf, timber, (x, h // 3), (x, h - 3), 2)
    pygame.draw.line(surf, timber, (4, h // 3 + 18), (w - 5, h // 3 + 18), 2)
    # roof
    pygame.draw.polygon(
        surf,
        roof,
        [(2, h // 3 + 4), (w // 2, 4), (w - 2, h // 3 + 4)],
    )
    pygame.draw.polygon(
        surf,
        _shade(roof, -20),
        [(8, h // 3), (w // 2, 12), (w - 8, h // 3)],
    )
    # door
    pygame.draw.rect(surf, timber, (w // 2 - 8, h - 28, 16, 26))
    pygame.draw.circle(surf, (180, 150, 60), (w // 2 + 4, h - 14), 2)
    # glowing windows
    pygame.draw.rect(surf, window, (12, h // 3 + 24, 14, 12))
    pygame.draw.rect(surf, window, (w - 28, h // 3 + 24, 14, 12))
    pygame.draw.line(surf, timber, (19, h // 3 + 24), (19, h // 3 + 36), 1)
    pygame.draw.line(surf, timber, (12, h // 3 + 30), (26, h // 3 + 30), 1)
    # hanging sign: grape cluster + board
    pygame.draw.rect(surf, (60, 40, 28), (w - 34, h // 3 - 2, 22, 16))
    pygame.draw.line(surf, timber, (w - 23, h // 3 - 8), (w - 23, h // 3 - 2), 2)
    pygame.draw.circle(surf, grape, (w - 28, h // 3 + 6), 3)
    pygame.draw.circle(surf, grape, (w - 23, h // 3 + 8), 3)
    pygame.draw.circle(surf, grape, (w - 18, h // 3 + 6), 3)
    pygame.draw.line(surf, vine, (w - 23, h // 3 + 2), (w - 23, h // 3 + 5), 1)
    # vines on wall
    for i in range(5):
        pygame.draw.line(surf, vine, (8 + i * 3, h // 3 + 8), (6 + i * 3, h - 8), 1)
        pygame.draw.circle(surf, grape, (7 + i * 3, h // 3 + 20 + (i % 3) * 6), 2)
    # barrels by door
    pygame.draw.ellipse(surf, (90, 60, 30), (w // 2 - 28, h - 16, 12, 12))
    pygame.draw.ellipse(surf, (80, 50, 25), (w // 2 + 16, h - 16, 12, 12))
    return surf


def _church(w: int, h: int, ts: int) -> pygame.Surface:
    """Village church — stone nave + steeple with cross."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    stone = (110, 108, 100)
    dark = (70, 68, 62)
    roof = (45, 42, 48)
    glass = (60, 90, 120)
    gold = (200, 180, 90)

    # nave
    pygame.draw.rect(surf, stone, (6, h // 3, w - 28, h - h // 3 - 2))
    for y in range(h // 3 + 4, h - 4, 8):
        pygame.draw.line(surf, dark, (8, y), (w - 30, y), 1)
    # roof of nave
    pygame.draw.polygon(
        surf,
        roof,
        [(4, h // 3 + 6), ((w - 22) // 2 + 4, 10), (w - 26, h // 3 + 6)],
    )
    # steeple tower (right)
    pygame.draw.rect(surf, _shade(stone, -10), (w - 30, 18, 24, h - 20))
    pygame.draw.polygon(surf, roof, [(w - 32, 20), (w - 18, 2), (w - 4, 20)])
    # cross
    pygame.draw.line(surf, gold, (w - 18, 0), (w - 18, 10), 2)
    pygame.draw.line(surf, gold, (w - 23, 4), (w - 13, 4), 2)
    # arched door
    pygame.draw.rect(surf, dark, (w // 3 - 6, h - 30, 18, 28))
    pygame.draw.ellipse(surf, dark, (w // 3 - 6, h - 40, 18, 16))
    # stained windows
    pygame.draw.rect(surf, glass, (14, h // 3 + 18, 10, 18))
    pygame.draw.rect(surf, glass, (30, h // 3 + 18, 10, 18))
    pygame.draw.line(surf, gold, (19, h // 3 + 18), (19, h // 3 + 36), 1)
    pygame.draw.line(surf, (140, 40, 50), (14, h // 3 + 27), (24, h // 3 + 27), 1)
    # steps
    pygame.draw.rect(surf, dark, (w // 3 - 10, h - 4, 26, 3))
    return surf


def _mansion(w: int, h: int, ts: int) -> pygame.Surface:
    """Burgomaster's mansion — larger, pale facade, columns, balcony."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    wall = (150, 140, 128)
    trim = (90, 80, 70)
    roof = (55, 40, 45)
    window = (40, 50, 70)
    door = (50, 35, 30)
    gold = (180, 160, 70)

    pygame.draw.rect(surf, wall, (4, h // 4, w - 8, h - h // 4 - 2))
    # roof with two peaks
    pygame.draw.polygon(surf, roof, [(2, h // 4 + 8), (w // 3, 4), (2 * w // 3, h // 4 + 8)])
    pygame.draw.polygon(surf, _shade(roof, 15), [(w // 3, h // 4 + 8), (2 * w // 3, 6), (w - 2, h // 4 + 8)])
    # chimney
    pygame.draw.rect(surf, trim, (w - 22, 8, 10, 22))
    pygame.draw.rect(surf, (30, 30, 30), (w - 24, 6, 14, 4))
    # columns
    for x in (12, w // 2 - 3, w - 18):
        pygame.draw.rect(surf, _shade(wall, 20), (x, h // 2, 5, h // 2 - 4))
        pygame.draw.rect(surf, trim, (x - 1, h // 2 - 2, 7, 3))
    # balcony
    pygame.draw.rect(surf, trim, (w // 2 - 20, h // 2 - 4, 40, 5))
    for i in range(5):
        pygame.draw.line(surf, gold, (w // 2 - 16 + i * 8, h // 2 - 4), (w // 2 - 16 + i * 8, h // 2 + 4), 1)
    # windows (many, dark — Kolyan's house gloom)
    for wx, wy in (
        (16, h // 3 + 8),
        (36, h // 3 + 8),
        (w - 40, h // 3 + 8),
        (w - 20, h // 3 + 8),
        (16, h // 2 + 12),
        (w - 28, h // 2 + 12),
    ):
        if 8 < wx < w - 14:
            pygame.draw.rect(surf, window, (wx, wy, 12, 14))
            pygame.draw.rect(surf, trim, (wx, wy, 12, 14), 1)
    # grand door
    pygame.draw.rect(surf, door, (w // 2 - 10, h - 32, 20, 30))
    pygame.draw.rect(surf, gold, (w // 2 - 10, h - 32, 20, 30), 1)
    pygame.draw.circle(surf, gold, (w // 2 + 5, h - 16), 2)
    # crest plaque
    pygame.draw.rect(surf, trim, (w // 2 - 8, h // 2 + 2, 16, 10))
    pygame.draw.circle(surf, gold, (w // 2, h // 2 + 7), 3)
    return surf


def _cottage(w: int, h: int, ts: int) -> pygame.Surface:
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    wall = (78, 70, 58)
    roof = (50, 42, 36)
    wood = (40, 30, 24)
    pygame.draw.rect(surf, wall, (3, h // 3, w - 6, h - h // 3 - 1))
    pygame.draw.polygon(surf, roof, [(1, h // 3 + 4), (w // 2, 4), (w - 1, h // 3 + 4)])
    pygame.draw.rect(surf, wood, (w // 2 - 6, h - 20, 12, 18))
    pygame.draw.rect(surf, (30, 40, 50), (8, h // 3 + 12, 10, 10))
    return surf


def _cemetery_plot(w: int, h: int, ts: int) -> pygame.Surface:
    """Cemetery — iron fence, tombstones, crooked cross."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    ground = (52, 56, 46)
    stone = (120, 120, 115)
    iron = (35, 35, 40)
    moss = (55, 75, 45)

    surf.fill((*ground, 180))
    # fence perimeter
    pygame.draw.rect(surf, iron, (1, 1, w - 2, h - 2), 2)
    for x in range(6, w - 4, 10):
        pygame.draw.line(surf, iron, (x, 1), (x, 8), 2)
        pygame.draw.circle(surf, iron, (x, 3), 2)
        pygame.draw.line(surf, iron, (x, h - 1), (x, h - 8), 2)
    # gate gap
    pygame.draw.rect(surf, ground, (w // 2 - 10, h - 4, 20, 5))
    # gravestones
    stones = [
        (12, h // 2 - 4, 10, 16),
        (30, h // 2 + 2, 12, 14),
        (50, h // 2 - 8, 9, 18),
        (w - 28, h // 2, 11, 15),
        (w - 48, h // 2 + 6, 10, 12),
    ]
    for x, y, sw, sh in stones:
        if x + sw < w - 4:
            pygame.draw.rect(surf, stone, (x, y, sw, sh))
            pygame.draw.ellipse(surf, stone, (x, y - 4, sw, 10))
            pygame.draw.rect(surf, moss, (x + 2, y + sh - 4, sw - 4, 3))
    # central cross
    pygame.draw.line(surf, stone, (w // 2, 10), (w // 2, h // 2), 3)
    pygame.draw.line(surf, stone, (w // 2 - 10, 22), (w // 2 + 10, 22), 3)
    return surf
