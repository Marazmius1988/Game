"""
Named building sprites for Village of Barovia.

Each type is visually distinct at a glance: roof silhouette, materials,
signage, and props unique to the place.
"""

from __future__ import annotations

from functools import lru_cache

import pygame

from game import config


def _shade(c: tuple[int, int, int], d: int) -> tuple[int, int, int]:
    return (max(0, min(255, c[0] + d)), max(0, min(255, c[1] + d)), max(0, min(255, c[2] + d)))


def _brick_wall(surf: pygame.Surface, rect: pygame.Rect, wall: tuple[int, int, int], mortar: tuple[int, int, int]) -> None:
    pygame.draw.rect(surf, wall, rect)
    bh, bw = 6, 10
    for row, y in enumerate(range(rect.top, rect.bottom, bh)):
        ox = (bw // 2) if row % 2 else 0
        for x in range(rect.left - ox, rect.right, bw + 1):
            br = pygame.Rect(max(rect.left, x), y, min(bw, rect.right - max(rect.left, x)), min(bh - 1, rect.bottom - y))
            if br.width > 2 and br.height > 1:
                pygame.draw.rect(surf, _shade(wall, (x + y) % 9 - 4), br)
                pygame.draw.rect(surf, mortar, br, 1)


def _roof_planks(surf: pygame.Surface, points: list[tuple[int, int]], roof: tuple[int, int, int]) -> None:
    pygame.draw.polygon(surf, roof, points)
    # ridge highlight
    if len(points) >= 3:
        pygame.draw.line(surf, _shade(roof, 25), points[0], points[1], 1)
        pygame.draw.line(surf, _shade(roof, 25), points[1], points[2], 1)


def _window(surf: pygame.Surface, x: int, y: int, w: int, h: int, glass: tuple[int, int, int], frame: tuple[int, int, int], *, lit: bool = True) -> None:
    g = glass if lit else _shade(glass, -40)
    pygame.draw.rect(surf, g, (x, y, w, h))
    pygame.draw.rect(surf, frame, (x, y, w, h), 1)
    pygame.draw.line(surf, frame, (x + w // 2, y), (x + w // 2, y + h), 1)
    pygame.draw.line(surf, frame, (x, y + h // 2), (x + w, y + h // 2), 1)
    if lit:
        pygame.draw.rect(surf, _shade(g, 40), (x + 1, y + 1, max(1, w // 3), max(1, h // 3)))


@lru_cache(maxsize=64)
def building_surface(building_type: str, tile_w: int, tile_h: int) -> pygame.Surface:
    ts = config.TILE_SIZE
    w, h = tile_w * ts, tile_h * ts
    builders = {
        "tavern": _tavern,
        "church": _church,
        "mansion": _mansion,
        "death_house": _death_house,
        "shop": _shop,
        "mad_mary": _mad_mary,
        "zombie_house": _zombie_house,
        "cottage": _cottage,
        "cemetery": _cemetery_plot,
    }
    fn = builders.get(building_type, _cottage)
    return fn(w, h, ts)


def _tavern(w: int, h: int, ts: int) -> pygame.Surface:
    """Blood of the Vine — warm inn, grape vines, hanging sign, barrels."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    wall = (98, 52, 44)
    timber = (48, 30, 24)
    roof = (72, 28, 34)
    window = (230, 180, 70)
    vine = (48, 90, 42)
    grape = (120, 28, 72)

    body = pygame.Rect(4, h // 3, w - 8, h - h // 3 - 2)
    _brick_wall(surf, body, wall, timber)
    for x in range(4, w - 4, ts):
        pygame.draw.line(surf, timber, (x, h // 3), (x, h - 3), 2)
    pygame.draw.line(surf, timber, (4, h // 3 + 18), (w - 5, h // 3 + 18), 2)
    _roof_planks(surf, [(2, h // 3 + 4), (w // 2, 4), (w - 2, h // 3 + 4)], roof)
    pygame.draw.polygon(surf, _shade(roof, -22), [(10, h // 3), (w // 2, 14), (w - 10, h // 3)])
    # chimney smoking
    pygame.draw.rect(surf, timber, (w - 22, 8, 10, 22))
    pygame.draw.ellipse(surf, (120, 120, 130), (w - 24, 2, 14, 8))
    pygame.draw.ellipse(surf, (150, 150, 160), (w - 20, 0, 10, 6))

    pygame.draw.rect(surf, timber, (w // 2 - 9, h - 30, 18, 28))
    pygame.draw.rect(surf, _shade(timber, 20), (w // 2 - 7, h - 28, 6, 10))
    pygame.draw.circle(surf, (200, 170, 70), (w // 2 + 5, h - 15), 2)
    _window(surf, 12, h // 3 + 22, 16, 14, window, timber)
    _window(surf, w - 30, h // 3 + 22, 16, 14, window, timber)

    # hanging grape sign
    pygame.draw.line(surf, timber, (w - 24, h // 3 - 10), (w - 24, h // 3), 2)
    pygame.draw.rect(surf, (55, 36, 26), (w - 38, h // 3 - 2, 28, 18))
    pygame.draw.rect(surf, (90, 60, 40), (w - 38, h // 3 - 2, 28, 18), 1)
    for gx, gy in ((w - 32, h // 3 + 6), (w - 27, h // 3 + 9), (w - 22, h // 3 + 6), (w - 27, h // 3 + 4)):
        pygame.draw.circle(surf, grape, (gx, gy), 3)
    pygame.draw.line(surf, vine, (w - 27, h // 3 + 1), (w - 27, h // 3 + 4), 1)

    for i in range(6):
        pygame.draw.line(surf, vine, (8 + i * 4, h // 3 + 6), (6 + i * 4, h - 10), 2)
        pygame.draw.circle(surf, grape, (7 + i * 4, h // 3 + 18 + (i % 3) * 7), 2)
    for bx in (w // 2 - 30, w // 2 + 18):
        pygame.draw.ellipse(surf, (95, 65, 32), (bx, h - 18, 14, 14))
        pygame.draw.ellipse(surf, (70, 45, 22), (bx, h - 18, 14, 14), 1)
        pygame.draw.line(surf, (180, 150, 60), (bx + 2, h - 11), (bx + 12, h - 11), 1)
    return surf


def _church(w: int, h: int, ts: int) -> pygame.Surface:
    """Village church — stone nave + steeple with cross."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    stone = (118, 114, 104)
    dark = (68, 66, 60)
    roof = (42, 40, 48)
    glass = (70, 100, 140)
    gold = (210, 185, 90)

    nave = pygame.Rect(6, h // 3, w - 28, h - h // 3 - 2)
    _brick_wall(surf, nave, stone, dark)
    _roof_planks(surf, [(4, h // 3 + 6), ((w - 22) // 2 + 4, 8), (w - 26, h // 3 + 6)], roof)
    # steeple
    pygame.draw.rect(surf, _shade(stone, -12), (w - 30, 16, 26, h - 18))
    for y in range(20, h - 4, 7):
        pygame.draw.line(surf, dark, (w - 28, y), (w - 6, y), 1)
    pygame.draw.polygon(surf, roof, [(w - 34, 18), (w - 17, 0), (w - 2, 18)])
    pygame.draw.line(surf, gold, (w - 17, -2), (w - 17, 12), 2)
    pygame.draw.line(surf, gold, (w - 24, 4), (w - 10, 4), 2)
    # rose window
    pygame.draw.circle(surf, glass, (w // 3 + 2, h // 2), 8)
    pygame.draw.circle(surf, gold, (w // 3 + 2, h // 2), 8, 1)
    pygame.draw.line(surf, gold, (w // 3 - 5, h // 2), (w // 3 + 9, h // 2), 1)
    pygame.draw.line(surf, gold, (w // 3 + 2, h // 2 - 7), (w // 3 + 2, h // 2 + 7), 1)
    _window(surf, 14, h // 3 + 16, 10, 20, glass, gold, lit=True)
    _window(surf, 30, h // 3 + 16, 10, 20, (140, 50, 70), gold, lit=True)
    pygame.draw.rect(surf, dark, (w // 3 - 8, h - 32, 20, 30))
    pygame.draw.ellipse(surf, dark, (w // 3 - 8, h - 42, 20, 18))
    pygame.draw.rect(surf, gold, (w // 3 - 8, h - 32, 20, 30), 1)
    for i in range(3):
        pygame.draw.rect(surf, dark, (w // 3 - 12 + i, h - 4 - i * 3, 28 - i * 2, 3))
    return surf


def _death_house(w: int, h: int, ts: int) -> pygame.Surface:
    """Durst Death House — tall dark manor, dead ivy, shuttered windows."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    wall = (58, 48, 52)
    trim = (28, 22, 26)
    roof = (30, 24, 28)
    window = (16, 14, 18)
    door = (22, 16, 14)
    ivy = (34, 46, 32)

    body = pygame.Rect(4, h // 5, w - 8, h - h // 5 - 2)
    _brick_wall(surf, body, wall, trim)
    _roof_planks(surf, [(2, h // 5 + 10), (w // 2, 2), (w - 2, h // 5 + 10)], roof)
    # twin chimneys
    pygame.draw.rect(surf, trim, (12, 4, 8, 26))
    pygame.draw.rect(surf, trim, (w - 22, 4, 8, 26))
    for wx, wy in (
        (12, h // 3),
        (28, h // 3),
        (w - 36, h // 3),
        (w - 20, h // 3),
        (14, h // 2 + 6),
        (w - 30, h // 2 + 6),
        (w // 2 - 6, h // 3 + 4),
    ):
        if 6 < wx < w - 14:
            pygame.draw.rect(surf, window, (wx, wy, 12, 14))
            pygame.draw.rect(surf, trim, (wx, wy, 12, 14), 1)
            pygame.draw.line(surf, trim, (wx, wy + 7), (wx + 12, wy + 7), 1)
            # shutters
            pygame.draw.rect(surf, _shade(trim, 15), (wx - 4, wy, 4, 14))
            pygame.draw.rect(surf, _shade(trim, 15), (wx + 12, wy, 4, 14))
    pygame.draw.rect(surf, door, (w // 2 - 10, h - 30, 20, 28))
    pygame.draw.rect(surf, (90, 70, 40), (w // 2 - 10, h - 30, 20, 28), 1)
    pygame.draw.circle(surf, (120, 90, 50), (w // 2 + 5, h - 15), 2)
    for i in range(0, h - 12, 5):
        pygame.draw.line(surf, ivy, (6, h // 5 + i), (12, h // 5 + i + 7), 2)
        pygame.draw.line(surf, ivy, (w - 8, h // 5 + i), (w - 14, h // 5 + i + 7), 2)
    return surf


def _mansion(w: int, h: int, ts: int) -> pygame.Surface:
    """Burgomaster's mansion — pale facade, columns, balcony."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    wall = (158, 148, 134)
    trim = (92, 82, 70)
    roof = (58, 42, 48)
    window = (38, 48, 68)
    door = (52, 36, 30)
    gold = (190, 165, 70)

    body = pygame.Rect(4, h // 4, w - 8, h - h // 4 - 2)
    pygame.draw.rect(surf, wall, body)
    for y in range(body.top + 4, body.bottom, 8):
        pygame.draw.line(surf, _shade(wall, -12), (body.left + 2, y), (body.right - 2, y), 1)
    _roof_planks(surf, [(2, h // 4 + 8), (w // 3, 4), (2 * w // 3, h // 4 + 8)], roof)
    _roof_planks(surf, [(w // 3, h // 4 + 8), (2 * w // 3, 6), (w - 2, h // 4 + 8)], _shade(roof, 12))
    pygame.draw.rect(surf, trim, (w - 24, 6, 12, 24))
    pygame.draw.rect(surf, (28, 28, 28), (w - 26, 4, 16, 5))
    for x in (14, w // 2 - 3, w - 20):
        pygame.draw.rect(surf, _shade(wall, 22), (x, h // 2, 6, h // 2 - 4))
        pygame.draw.rect(surf, trim, (x - 1, h // 2 - 3, 8, 4))
        pygame.draw.circle(surf, gold, (x + 3, h // 2 - 1), 2)
    pygame.draw.rect(surf, trim, (w // 2 - 22, h // 2 - 5, 44, 6))
    for i in range(6):
        pygame.draw.line(surf, gold, (w // 2 - 18 + i * 7, h // 2 - 5), (w // 2 - 18 + i * 7, h // 2 + 4), 1)
    for wx, wy in (
        (16, h // 3 + 6),
        (38, h // 3 + 6),
        (w - 42, h // 3 + 6),
        (w - 22, h // 3 + 6),
        (16, h // 2 + 12),
        (w - 30, h // 2 + 12),
    ):
        if 8 < wx < w - 14:
            _window(surf, wx, wy, 14, 16, window, trim, lit=False)
    pygame.draw.rect(surf, door, (w // 2 - 12, h - 34, 24, 32))
    pygame.draw.rect(surf, gold, (w // 2 - 12, h - 34, 24, 32), 2)
    pygame.draw.circle(surf, gold, (w // 2 + 6, h - 17), 3)
    pygame.draw.rect(surf, trim, (w // 2 - 10, h // 2 + 2, 20, 12))
    pygame.draw.circle(surf, gold, (w // 2, h // 2 + 8), 4)
    pygame.draw.line(surf, gold, (w // 2, h // 2 + 4), (w // 2, h // 2 + 12), 1)
    return surf


def _shop(w: int, h: int, ts: int) -> pygame.Surface:
    """Bildrath's Mercantile — shuttered shop with hanging trade sign."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    wall = (92, 78, 58)
    timber = (45, 32, 24)
    roof = (58, 50, 40)
    shutter = (38, 32, 28)
    sign = (130, 95, 40)

    body = pygame.Rect(4, h // 3, w - 8, h - h // 3 - 2)
    _brick_wall(surf, body, wall, timber)
    _roof_planks(surf, [(2, h // 3 + 4), (w // 2, 4), (w - 2, h // 3 + 4)], roof)
    for wx in (10, w - 32):
        pygame.draw.rect(surf, shutter, (wx, h // 3 + 16, 20, 16))
        pygame.draw.line(surf, timber, (wx + 10, h // 3 + 16), (wx + 10, h // 3 + 32), 2)
        pygame.draw.line(surf, timber, (wx, h // 3 + 24), (wx + 20, h // 3 + 24), 1)
    pygame.draw.rect(surf, timber, (w // 2 - 9, h - 28, 18, 26))
    pygame.draw.rect(surf, _shade(timber, 25), (w // 2 - 6, h - 22, 5, 8))
    pygame.draw.line(surf, timber, (w - 22, h // 3 - 8), (w - 22, h // 3 + 2), 2)
    pygame.draw.rect(surf, sign, (w - 40, h // 3, 34, 16))
    pygame.draw.rect(surf, timber, (w - 40, h // 3, 34, 16), 1)
    # rope / crate icons on sign
    pygame.draw.circle(surf, (200, 170, 70), (w - 30, h // 3 + 8), 4)
    pygame.draw.rect(surf, timber, (w - 20, h // 3 + 4, 8, 8), 1)
    pygame.draw.line(surf, (180, 150, 80), (w - 18, h // 3 + 6), (w - 14, h // 3 + 10), 1)
    for cx in (w // 2 - 26, w // 2 + 14):
        pygame.draw.rect(surf, (100, 75, 42), (cx, h - 16, 14, 12))
        pygame.draw.line(surf, timber, (cx, h - 10), (cx + 14, h - 10), 1)
        pygame.draw.line(surf, timber, (cx + 7, h - 16), (cx + 7, h - 4), 1)
    return surf


def _mad_mary(w: int, h: int, ts: int) -> pygame.Surface:
    """Mad Mary's townhouse — boarded two-storey, weeping gloom."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    wall = (62, 56, 68)
    roof = (40, 36, 46)
    board = (52, 40, 28)
    dark = (18, 16, 22)

    body = pygame.Rect(4, h // 4, w - 8, h - h // 4 - 2)
    _brick_wall(surf, body, wall, dark)
    _roof_planks(surf, [(2, h // 4 + 6), (w // 2, 2), (w - 2, h // 4 + 6)], roof)
    for wx in (10, w // 2 - 8, w - 26):
        pygame.draw.rect(surf, dark, (wx, h // 3, 16, 14))
        pygame.draw.line(surf, board, (wx, h // 3), (wx + 16, h // 3 + 14), 2)
        pygame.draw.line(surf, board, (wx + 16, h // 3), (wx, h // 3 + 14), 2)
        pygame.draw.line(surf, board, (wx + 8, h // 3), (wx + 8, h // 3 + 14), 1)
    pygame.draw.rect(surf, board, (w // 2 - 12, h - 32, 24, 30))
    for i in range(5):
        pygame.draw.line(surf, dark, (w // 2 - 12, h - 30 + i * 6), (w // 2 + 12, h - 30 + i * 6), 1)
    # weeping streaks
    for i in range(4):
        pygame.draw.line(surf, (40, 50, 60), (14 + i * 10, h // 3 + 16), (12 + i * 10, h - 8), 1)
    pygame.draw.circle(surf, (170, 145, 125), (w // 2 + 18, h - 10), 4)
    pygame.draw.line(surf, (140, 40, 55), (w // 2 + 16, h - 8), (w // 2 + 20, h - 5), 1)
    pygame.draw.line(surf, (140, 40, 55), (w // 2 + 18, h - 10), (w // 2 + 18, h - 4), 1)
    return surf


def _zombie_house(w: int, h: int, ts: int) -> pygame.Surface:
    """Strahd zombie house — rotten cottage, claw marks, ajar door."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    wall = (54, 60, 48)
    roof = (36, 40, 34)
    wood = (30, 26, 22)
    stain = (42, 58, 36)

    body = pygame.Rect(3, h // 3, w - 6, h - h // 3 - 1)
    _brick_wall(surf, body, wall, wood)
    _roof_planks(surf, [(1, h // 3 + 4), (w // 2, 4), (w - 1, h // 3 + 4)], roof)
    # missing roof tile
    pygame.draw.polygon(surf, (20, 22, 18), [(w // 2 + 8, 12), (w // 2 + 18, h // 3), (w // 2 + 4, h // 3)])
    pygame.draw.ellipse(surf, stain, (6, h - 22, 18, 12))
    pygame.draw.ellipse(surf, stain, (w - 26, h // 3 + 6, 16, 14))
    pygame.draw.rect(surf, wood, (8, h // 3 + 14, 16, 14))
    for i in range(4):
        pygame.draw.line(surf, (15, 15, 15), (8 + i, h // 3 + 12), (20 + i, h // 3 + 28), 1)
    pygame.draw.rect(surf, wood, (w // 2 - 7, h - 24, 14, 22))
    pygame.draw.line(surf, (100, 110, 70), (w // 2 + 6, h - 22), (w // 2 + 6, h - 4), 3)
    # bones near stoop
    pygame.draw.line(surf, (180, 175, 160), (w // 2 - 18, h - 6), (w // 2 - 10, h - 4), 2)
    return surf


def _cottage(w: int, h: int, ts: int) -> pygame.Surface:
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    wall = (82, 72, 58)
    roof = (52, 42, 36)
    wood = (40, 30, 24)
    body = pygame.Rect(3, h // 3, w - 6, h - h // 3 - 1)
    _brick_wall(surf, body, wall, wood)
    _roof_planks(surf, [(1, h // 3 + 4), (w // 2, 4), (w - 1, h // 3 + 4)], roof)
    pygame.draw.rect(surf, wood, (w // 2 - 7, h - 22, 14, 20))
    _window(surf, 8, h // 3 + 12, 12, 12, (40, 55, 70), wood, lit=False)
    pygame.draw.rect(surf, wood, (w - 18, 10, 8, 16))
    return surf


def _cemetery_plot(w: int, h: int, ts: int) -> pygame.Surface:
    """Cemetery — iron fence, tombstones, crooked cross."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    ground = (50, 54, 44)
    stone = (125, 125, 118)
    iron = (32, 32, 38)
    moss = (55, 78, 45)

    surf.fill((*ground, 200))
    for i in range(0, w, 4):
        for j in range(0, h, 4):
            if (i + j) % 8 == 0:
                surf.set_at((i, j), (*_shade(ground, -10), 220))
    pygame.draw.rect(surf, iron, (1, 1, w - 2, h - 2), 2)
    for x in range(6, w - 4, 9):
        pygame.draw.line(surf, iron, (x, 1), (x, 10), 2)
        pygame.draw.polygon(surf, iron, [(x, 1), (x - 3, 6), (x + 3, 6)])
        pygame.draw.line(surf, iron, (x, h - 1), (x, h - 10), 2)
    pygame.draw.rect(surf, ground, (w // 2 - 12, h - 5, 24, 6))
    # gate posts
    pygame.draw.rect(surf, iron, (w // 2 - 14, h - 18, 3, 16))
    pygame.draw.rect(surf, iron, (w // 2 + 11, h - 18, 3, 16))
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
            pygame.draw.ellipse(surf, stone, (x, y - 5, sw, 12))
            pygame.draw.rect(surf, _shade(stone, -25), (x, y, sw, sh), 1)
            pygame.draw.rect(surf, moss, (x + 2, y + sh - 4, sw - 4, 3))
            pygame.draw.line(surf, _shade(stone, -40), (x + 3, y + 4), (x + sw - 3, y + 4), 1)
    pygame.draw.line(surf, stone, (w // 2, 8), (w // 2, h // 2 + 2), 3)
    pygame.draw.line(surf, stone, (w // 2 - 12, 20), (w // 2 + 12, 20), 3)
    pygame.draw.circle(surf, moss, (w // 2 + 2, h // 3), 3)
    return surf
