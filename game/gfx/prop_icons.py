"""Procedural icons for interior props/items so they match their names."""

from __future__ import annotations

import math

import pygame


def _shade(c: tuple[int, int, int], d: int) -> tuple[int, int, int]:
    return (max(0, min(255, c[0] + d)), max(0, min(255, c[1] + d)), max(0, min(255, c[2] + d)))


def draw_named_prop(
    surf: pygame.Surface,
    *,
    name: str,
    obj_id: str,
    kind: str,
    px: int,
    py: int,
    ts: int,
) -> None:
    """Draw a readable pixel prop inside the tile at (px, py)."""
    key = f"{obj_id} {name}".lower()
    pad = max(2, ts // 10)
    box = pygame.Rect(px + pad, py + pad, ts - pad * 2, ts - pad * 2)

    if any(w in key for w in ("бокал", "cup", "wine_cup", "glass")):
        _draw_wine_glass(surf, box)
    elif any(w in key for w in ("кувшин", "jug", "wine_jug", "pitcher")):
        _draw_jug(surf, box)
    # Chairs before "камин" — "Кресла у камина" must not become a hearth
    elif any(w in key for w in ("кресл", "chair", "armchair", "den")):
        _draw_armchairs(surf, box)
    elif any(w in key for w in ("очаг", "hearth", "fireplace")) or (
        "камин" in key and "кресл" not in key and "chair" not in key
    ):
        _draw_hearth(surf, box)
    elif any(w in key for w in ("обеден", "dining", "стол")) or "table" in key:
        _draw_dining_table(surf, box)
    elif any(w in key for w in ("игруш", "toys", "toy")):
        _draw_toys(surf, box)
    elif any(w in key for w in ("уголок", "children_remains", "детск")):
        _draw_children_corner(surf, box)
    elif any(w in key for w in ("сундук", "trunk", "chest")):
        _draw_chest(surf, box)
    elif any(w in key for w in ("портрет", "portrait")):
        _draw_portrait(surf, box)
    elif any(w in key for w in ("верёв", "верев", "rope")):
        _draw_rope(surf, box)
    elif any(w in key for w in ("факел", "torch")):
        _draw_torch(surf, box)
    elif any(w in key for w in ("пайк", "ration", "еда", "хлеб")):
        _draw_rations(surf, box)
    elif any(w in key for w in ("лестниц", "stairs", "люк", "portal")) or kind == "portal":
        _draw_stairs(surf, box)
    elif any(w in key for w in ("дневн", "journal", "книга", "book")):
        _draw_book(surf, box)
    elif any(w in key for w in ("лент", "ribbon")):
        _draw_ribbon(surf, box)
    elif any(w in key for w in ("маск", "mask")):
        _draw_mask(surf, box)
    elif any(w in key for w in ("метл", "broom", "швабр")):
        _draw_broom(surf, box)
    elif any(w in key for w in ("доспех", "armor")):
        _draw_armor(surf, box)
    elif any(w in key for w in ("гроб", "coffin")):
        _draw_coffin(surf, box)
    elif any(w in key for w in ("колыб", "crib")):
        _draw_crib(surf, box)
    elif any(w in key for w in ("алтар", "altar")):
        _draw_altar(surf, box)
    elif any(w in key for w in ("ритуал", "ritual")):
        _draw_ritual_circle(surf, box)
    elif any(w in key for w in ("ламп", "lamp")):
        _draw_lamp(surf, box)
    elif any(w in key for w in ("скамь", "pew", "лавка")):
        _draw_pew(surf, box)
    elif any(w in key for w in ("надгроб", "grave", "крест", "могил")):
        _draw_gravestone(surf, box)
    elif any(w in key for w in ("клетк", "cage")):
        _draw_cage(surf, box)
    elif any(w in key for w in ("цеп", "chain")):
        _draw_chain(surf, box)
    elif any(w in key for w in ("солнц", "symbol_sun", "символ")):
        _draw_sun_symbol(surf, box)
    elif any(w in key for w in ("кукл", "doll")):
        _draw_doll(surf, box)
    elif any(w in key for w in ("гниль", "rot")):
        _draw_rot(surf, box)
    elif any(w in key for w in ("ограда", "gate", "iron")):
        _draw_gate(surf, box)
    elif kind == "item":
        _draw_loot_bag(surf, box)
    else:
        _draw_generic_prop(surf, box)


def _draw_wine_glass(surf: pygame.Surface, box: pygame.Rect) -> None:
    cx, cy = box.centerx, box.centery
    stem = max(2, box.w // 12)
    bowl_w = max(6, box.w // 2)
    # glass bowl outline
    pygame.draw.polygon(
        surf,
        (190, 210, 220),
        [
            (cx - bowl_w // 2, cy - box.h // 4),
            (cx + bowl_w // 2, cy - box.h // 4),
            (cx + bowl_w // 5, cy + box.h // 10),
            (cx - bowl_w // 5, cy + box.h // 10),
        ],
    )
    pygame.draw.polygon(
        surf,
        (40, 50, 55),
        [
            (cx - bowl_w // 2, cy - box.h // 4),
            (cx + bowl_w // 2, cy - box.h // 4),
            (cx + bowl_w // 5, cy + box.h // 10),
            (cx - bowl_w // 5, cy + box.h // 10),
        ],
        1,
    )
    # red wine fill
    wine_w = max(4, bowl_w * 2 // 3)
    pygame.draw.rect(
        surf,
        (150, 30, 45),
        (cx - wine_w // 2, cy - box.h // 5, wine_w, max(4, box.h // 5)),
    )
    pygame.draw.rect(
        surf,
        (190, 60, 70),
        (cx - wine_w // 2 + 1, cy - box.h // 5 + 1, max(1, wine_w // 3), max(2, box.h // 8)),
    )
    pygame.draw.line(surf, (210, 220, 230), (cx, cy + box.h // 10), (cx, cy + box.h // 3), stem)
    pygame.draw.line(
        surf,
        (210, 220, 230),
        (cx - box.w // 5, cy + box.h // 3),
        (cx + box.w // 5, cy + box.h // 3),
        stem + 1,
    )


def _draw_jug(surf: pygame.Surface, box: pygame.Rect) -> None:
    body = pygame.Rect(box.x + box.w // 5, box.y + box.h // 4, box.w * 3 // 5, box.h // 2)
    pygame.draw.ellipse(surf, (130, 95, 60), body)
    pygame.draw.ellipse(surf, (70, 50, 30), body, 2)
    # highlight band
    pygame.draw.ellipse(
        surf,
        (160, 120, 75),
        (body.x + 3, body.y + 3, body.w - 6, body.h // 3),
    )
    pygame.draw.rect(surf, (110, 80, 50), (body.centerx - 4, box.y + box.h // 7, 8, box.h // 5))
    pygame.draw.ellipse(surf, (90, 65, 40), (body.centerx - 5, box.y + box.h // 8, 10, 6))
    pygame.draw.arc(surf, (150, 115, 70), (body.right - 10, body.y + 4, 16, body.h // 2), -1.2, 1.2, 3)
    pygame.draw.ellipse(surf, (150, 40, 50), (body.x + 5, body.y + 5, body.w - 10, body.h // 4))


def _draw_hearth(surf: pygame.Surface, box: pygame.Rect) -> None:
    stone = (95, 92, 86)
    dark = (48, 44, 42)
    pygame.draw.rect(surf, stone, box)
    # brick pattern
    bh = max(4, box.h // 5)
    for row, y in enumerate(range(box.top, box.bottom, bh)):
        ox = bh if row % 2 else 0
        for x in range(box.left - ox, box.right, bh * 2):
            br = pygame.Rect(max(box.left, x), y, min(bh * 2 - 1, box.right - max(box.left, x)), min(bh - 1, box.bottom - y))
            if br.w > 2:
                pygame.draw.rect(surf, _shade(stone, (x + y) % 7 - 3), br)
                pygame.draw.rect(surf, dark, br, 1)
    pygame.draw.rect(surf, dark, box, 2)
    inner = box.inflate(-box.w // 4, -box.h // 3)
    inner.y += box.h // 8
    pygame.draw.rect(surf, (22, 18, 16), inner)
    pygame.draw.rect(surf, (40, 30, 24), (inner.x, inner.bottom - 4, inner.w, 4))
    # layered flames
    pygame.draw.polygon(
        surf,
        (200, 80, 30),
        [
            (inner.centerx, inner.y + 1),
            (inner.centerx - inner.w // 2, inner.bottom - 2),
            (inner.centerx + inner.w // 2, inner.bottom - 2),
        ],
    )
    pygame.draw.polygon(
        surf,
        (240, 140, 40),
        [
            (inner.centerx, inner.y + inner.h // 5),
            (inner.centerx - inner.w // 3, inner.bottom - 3),
            (inner.centerx + inner.w // 3, inner.bottom - 3),
        ],
    )
    pygame.draw.polygon(
        surf,
        (255, 220, 100),
        [
            (inner.centerx, inner.y + inner.h // 3),
            (inner.centerx - inner.w // 6, inner.bottom - 4),
            (inner.centerx + inner.w // 6, inner.bottom - 4),
        ],
    )


def _draw_rope(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.ellipse(surf, (150, 120, 70), box.inflate(-4, -box.h // 4))
    pygame.draw.ellipse(surf, (100, 80, 45), box.inflate(-4, -box.h // 4), 2)
    pygame.draw.arc(surf, (180, 150, 90), box.inflate(-10, -box.h // 3), 0.4, 5.5, 2)


def _draw_torch(surf: pygame.Surface, box: pygame.Rect) -> None:
    cx = box.centerx
    pygame.draw.rect(surf, (90, 60, 35), (cx - 2, box.centery - 2, 4, box.h // 2))
    pygame.draw.circle(surf, (255, 160, 50), (cx, box.y + box.h // 3), max(3, box.w // 7))
    pygame.draw.circle(surf, (255, 220, 120), (cx, box.y + box.h // 3 - 1), max(2, box.w // 12))


def _draw_rations(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surf, (140, 100, 55), box.inflate(-6, -box.h // 4))
    pygame.draw.rect(surf, (90, 60, 30), box.inflate(-6, -box.h // 4), 1)
    pygame.draw.line(surf, (180, 140, 80), (box.x + 8, box.centery), (box.right - 8, box.centery), 2)


def _draw_stairs(surf: pygame.Surface, box: pygame.Rect) -> None:
    steps = 4
    for i in range(steps):
        r = pygame.Rect(
            box.x + i * (box.w // steps),
            box.y + i * (box.h // (steps + 1)),
            box.w - i * (box.w // steps),
            box.h // (steps + 1),
        )
        pygame.draw.rect(surf, _shade((70, 55, 45), i * 8), r)
        pygame.draw.rect(surf, (40, 30, 25), r, 1)


def _draw_book(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surf, (90, 40, 40), box.inflate(-4, -box.h // 5))
    pygame.draw.rect(surf, (200, 190, 170), box.inflate(-8, -box.h // 4))
    pygame.draw.line(surf, (120, 50, 50), (box.centerx, box.y + 6), (box.centerx, box.bottom - 6), 2)


def _draw_ribbon(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.lines(
        surf,
        (180, 60, 90),
        False,
        [
            (box.x + 4, box.y + 6),
            (box.centerx, box.centery),
            (box.right - 4, box.y + 8),
            (box.centerx + 2, box.bottom - 4),
        ],
        max(2, box.w // 10),
    )


def _draw_mask(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.ellipse(surf, (40, 40, 48), box.inflate(-4, -6))
    pygame.draw.ellipse(surf, (20, 20, 24), box.inflate(-4, -6), 1)
    pygame.draw.circle(surf, (180, 40, 40), (box.centerx - 5, box.centery - 2), 2)
    pygame.draw.circle(surf, (180, 40, 40), (box.centerx + 5, box.centery - 2), 2)


def _draw_broom(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.line(surf, (110, 80, 45), (box.x + 6, box.bottom - 4), (box.right - 6, box.y + 4), 3)
    pygame.draw.polygon(
        surf,
        (160, 140, 90),
        [
            (box.right - 10, box.y + 4),
            (box.right - 2, box.y + 14),
            (box.right - 14, box.y + 16),
        ],
    )


def _draw_armor(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surf, (120, 120, 130), (box.centerx - 6, box.y + 8, 12, 16))
    pygame.draw.circle(surf, (140, 140, 150), (box.centerx, box.y + 8), 5)
    pygame.draw.rect(surf, (90, 90, 100), (box.centerx - 10, box.y + 12, 6, 14))
    pygame.draw.rect(surf, (90, 90, 100), (box.centerx + 4, box.y + 12, 6, 14))


def _draw_coffin(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surf, (70, 50, 35), box.inflate(-2, -box.h // 5))
    pygame.draw.rect(surf, (40, 28, 18), box.inflate(-2, -box.h // 5), 2)
    pygame.draw.line(surf, (160, 140, 60), (box.centerx, box.y + 6), (box.centerx, box.bottom - 6), 2)


def _draw_crib(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surf, (120, 95, 70), box.inflate(-4, -box.h // 4))
    for i in range(4):
        x = box.x + 6 + i * (box.w // 5)
        pygame.draw.line(surf, (90, 70, 50), (x, box.y + 6), (x, box.bottom - 6), 1)


def _draw_loot_bag(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.ellipse(surf, (180, 150, 60), box.inflate(-4, -6))
    pygame.draw.ellipse(surf, (100, 80, 30), box.inflate(-4, -6), 1)
    pygame.draw.circle(surf, (220, 190, 80), (box.centerx, box.centery - 2), max(2, box.w // 10))


def _draw_altar(surf: pygame.Surface, box: pygame.Rect) -> None:
    # Stone slab with cloth, candles, and a cult mark — not a dining table
    base = box.inflate(-2, -box.h // 6)
    pygame.draw.rect(surf, (70, 68, 72), base)
    pygame.draw.rect(surf, (40, 38, 42), base, 2)
    cloth = pygame.Rect(base.x + 3, base.y + 2, base.w - 6, max(4, base.h // 3))
    pygame.draw.rect(surf, (90, 28, 40), cloth)
    pygame.draw.rect(surf, (140, 48, 62), cloth, 1)
    # Candles
    for ox in (-base.w // 4, base.w // 4):
        cx = base.centerx + ox
        pygame.draw.rect(surf, (210, 200, 175), (cx - 1, base.y - 2, 3, 5))
        pygame.draw.circle(surf, (255, 170, 60), (cx, base.y - 3), 2)
    # Mark
    pygame.draw.circle(surf, (200, 160, 70), (base.centerx, base.centery + 2), max(3, box.w // 10), 1)
    pygame.draw.line(
        surf,
        (200, 160, 70),
        (base.centerx, base.centery - 2),
        (base.centerx, base.centery + 6),
        1,
    )


def _draw_armchairs(surf: pygame.Surface, box: pygame.Rect) -> None:
    """Two wing chairs facing a hearth — wood + cushion, not a fireplace."""
    wood = (92, 64, 42)
    dark = (50, 34, 22)
    cush = (90, 50, 55)
    # Left chair
    left = pygame.Rect(box.x + 1, box.y + box.h // 5, box.w // 2 - 3, box.h * 3 // 5)
    pygame.draw.rect(surf, wood, left)
    pygame.draw.rect(surf, dark, left, 1)
    pygame.draw.rect(surf, cush, (left.x + 2, left.y + left.h // 3, left.w - 4, left.h // 3))
    pygame.draw.rect(surf, wood, (left.x, left.y - 4, left.w, 5))  # back
    # Right chair
    right = pygame.Rect(box.centerx + 1, box.y + box.h // 5, box.w // 2 - 3, box.h * 3 // 5)
    pygame.draw.rect(surf, wood, right)
    pygame.draw.rect(surf, dark, right, 1)
    pygame.draw.rect(surf, cush, (right.x + 2, right.y + right.h // 3, right.w - 4, right.h // 3))
    pygame.draw.rect(surf, wood, (right.x, right.y - 4, right.w, 5))
    # Small rug between
    pygame.draw.ellipse(
        surf,
        (60, 40, 35),
        (box.centerx - box.w // 6, box.bottom - box.h // 4, box.w // 3, box.h // 6),
    )


def _draw_dining_table(surf: pygame.Surface, box: pygame.Rect) -> None:
    top = pygame.Rect(box.x + 2, box.y + box.h // 4, box.w - 4, box.h // 3)
    pygame.draw.rect(surf, (110, 78, 48), top)
    pygame.draw.rect(surf, (60, 40, 25), top, 1)
    # Legs
    pygame.draw.rect(surf, (70, 48, 30), (top.x + 2, top.bottom, 3, box.h // 4))
    pygame.draw.rect(surf, (70, 48, 30), (top.right - 5, top.bottom, 3, box.h // 4))
    # Place settings
    for i in range(3):
        px = top.x + 4 + i * max(4, top.w // 3)
        pygame.draw.ellipse(surf, (200, 200, 190), (px, top.y + 3, 5, 4))
        pygame.draw.line(surf, (160, 160, 170), (px + 6, top.y + 2), (px + 6, top.y + 8), 1)


def _draw_toys(surf: pygame.Surface, box: pygame.Rect) -> None:
    # Wooden horse + ball + blocks
    pygame.draw.ellipse(surf, (140, 100, 60), (box.x + 2, box.centery - 2, box.w // 2, box.h // 3))
    pygame.draw.circle(surf, (120, 85, 50), (box.x + 6, box.centery + 4), 3)
    pygame.draw.circle(surf, (120, 85, 50), (box.x + box.w // 3, box.centery + 4), 3)
    pygame.draw.circle(surf, (180, 60, 70), (box.right - 8, box.centery), max(3, box.w // 10))
    pygame.draw.rect(surf, (80, 120, 90), (box.centerx, box.y + 4, 5, 5))
    pygame.draw.rect(surf, (90, 90, 140), (box.centerx + 6, box.y + 6, 5, 5))


def _draw_children_corner(surf: pygame.Surface, box: pygame.Rect) -> None:
    # Floorboards + toys pile + peek of ribbon
    pygame.draw.rect(surf, (72, 52, 36), box.inflate(-2, -4))
    for i in range(3):
        y = box.y + 4 + i * max(3, box.h // 5)
        pygame.draw.line(surf, (50, 36, 24), (box.x + 3, y), (box.right - 3, y), 1)
    pygame.draw.circle(surf, (200, 170, 120), (box.centerx - 4, box.centery), 4)
    pygame.draw.rect(surf, (160, 60, 90), (box.centerx + 2, box.centery - 2, 8, 3))
    pygame.draw.polygon(
        surf,
        (90, 70, 50),
        [
            (box.x + 4, box.bottom - 6),
            (box.x + 10, box.bottom - 14),
            (box.x + 14, box.bottom - 6),
        ],
    )


def _draw_chest(surf: pygame.Surface, box: pygame.Rect) -> None:
    body = box.inflate(-4, -box.h // 4)
    pygame.draw.rect(surf, (100, 70, 40), body)
    pygame.draw.rect(surf, (55, 35, 20), body, 2)
    pygame.draw.line(surf, (160, 130, 70), (body.x, body.centery), (body.right, body.centery), 2)
    pygame.draw.rect(surf, (180, 150, 60), (body.centerx - 3, body.centery - 3, 6, 6))
    # Lid hint
    pygame.draw.ellipse(surf, (120, 85, 50), (body.x, body.y - 3, body.w, 8))


def _draw_portrait(surf: pygame.Surface, box: pygame.Rect) -> None:
    frame = box.inflate(-4, -6)
    pygame.draw.rect(surf, (120, 90, 50), frame)
    pygame.draw.rect(surf, (40, 30, 20), frame, 2)
    inner = frame.inflate(-4, -4)
    pygame.draw.rect(surf, (70, 80, 90), inner)
    pygame.draw.circle(surf, (200, 170, 140), (inner.centerx, inner.y + 6), 4)
    pygame.draw.rect(surf, (60, 50, 80), (inner.centerx - 5, inner.y + 11, 10, 10))


def _draw_ritual_circle(surf: pygame.Surface, box: pygame.Rect) -> None:
    """Top-down occult circle: stone rings, runes, candles, inner sigil — not a person."""
    cx, cy = box.centerx, box.centery
    r = max(10, min(box.w, box.h) // 2 - 1)

    # Scorched floor under the circle
    glow = pygame.Surface((box.w + 4, box.h + 4), pygame.SRCALPHA)
    pygame.draw.circle(glow, (90, 20, 35, 70), (glow.get_width() // 2, glow.get_height() // 2), r + 2)
    surf.blit(glow, (box.x - 2, box.y - 2))

    # Outer stone disk
    pygame.draw.circle(surf, (42, 38, 44), (cx, cy), r)
    pygame.draw.circle(surf, (28, 24, 30), (cx, cy), r, max(2, r // 12))
    pygame.draw.circle(surf, (70, 62, 72), (cx, cy), max(4, r - 2), 1)

    # Mid etched ring
    mid = max(6, r * 3 // 4)
    pygame.draw.circle(surf, (96, 28, 42), (cx, cy), mid, max(2, r // 14))
    pygame.draw.circle(surf, (140, 48, 62), (cx, cy), mid - 1, 1)

    # Inner pool of dark residue
    inner = max(4, r // 2)
    pygame.draw.circle(surf, (24, 12, 18), (cx, cy), inner)
    pygame.draw.circle(surf, (120, 30, 48), (cx, cy), inner, 1)

    # Geometric sigil (star + cross + diamond) — reads as ritual mark, not a face
    tip = max(3, inner - 1)
    star = []
    for i in range(5):
        ang = math.radians(-90 + i * 144)
        star.append((cx + int(math.cos(ang) * tip), cy + int(math.sin(ang) * tip)))
    pygame.draw.lines(surf, (200, 70, 90), True, star, max(1, r // 16))
    pygame.draw.circle(surf, (220, 140, 80), (cx, cy), max(2, r // 14))
    pygame.draw.line(surf, (160, 50, 70), (cx, cy - tip), (cx, cy + tip), 1)
    pygame.draw.line(surf, (160, 50, 70), (cx - tip, cy), (cx + tip, cy), 1)
    # Diamond around core
    d = max(3, tip // 2)
    pygame.draw.polygon(
        surf,
        (180, 60, 80),
        [(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)],
        1,
    )

    # Rune ticks on the mid ring
    rune_r = mid
    for i in range(12):
        ang = math.radians(i * 30 + 8)
        x1 = cx + int(math.cos(ang) * (rune_r - max(2, r // 10)))
        y1 = cy + int(math.sin(ang) * (rune_r - max(2, r // 10)))
        x2 = cx + int(math.cos(ang) * (rune_r + max(1, r // 18)))
        y2 = cy + int(math.sin(ang) * (rune_r + max(1, r // 18)))
        color = (210, 170, 90) if i % 3 == 0 else (140, 48, 62)
        pygame.draw.line(surf, color, (x1, y1), (x2, y2), 1)
        if i % 3 == 0:
            pygame.draw.circle(surf, (200, 160, 70), (x2, y2), max(1, r // 22))

    # Candle stubs around the outer rim
    candle_r = r - max(2, r // 10)
    for i in range(8):
        ang = math.radians(i * 45 - 90)
        bx = cx + int(math.cos(ang) * candle_r)
        by = cy + int(math.sin(ang) * candle_r)
        pygame.draw.rect(surf, (210, 200, 175), (bx - 1, by - 2, 3, 4))
        pygame.draw.rect(surf, (90, 70, 40), (bx - 1, by + 1, 3, 1))
        # flame
        pygame.draw.circle(surf, (255, 160, 50), (bx, by - 3), 2)
        pygame.draw.circle(surf, (255, 230, 140), (bx, by - 4), 1)

    # Soft crimson halo (readable at a glance)
    ring = pygame.Surface((r * 2 + 6, r * 2 + 6), pygame.SRCALPHA)
    pygame.draw.circle(
        ring,
        (180, 40, 60, 55),
        (ring.get_width() // 2, ring.get_height() // 2),
        r + 1,
        max(2, r // 10),
    )
    surf.blit(ring, (cx - ring.get_width() // 2, cy - ring.get_height() // 2))


def _draw_lamp(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surf, (70, 55, 40), (box.centerx - 2, box.centery, 4, box.h // 3))
    pygame.draw.ellipse(surf, (220, 180, 80), (box.centerx - 8, box.y + 6, 16, 14))
    pygame.draw.ellipse(surf, (255, 230, 140), (box.centerx - 4, box.y + 9, 8, 8))


def _draw_pew(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surf, (90, 70, 50), (box.x + 2, box.centery - 4, box.w - 4, 10))
    pygame.draw.rect(surf, (70, 55, 40), (box.x + 2, box.y + 6, 4, box.h // 2))
    pygame.draw.rect(surf, (70, 55, 40), (box.right - 6, box.y + 6, 4, box.h // 2))


def _draw_gravestone(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surf, (120, 120, 115), (box.centerx - 8, box.y + 8, 16, box.h // 2))
    pygame.draw.ellipse(surf, (120, 120, 115), (box.centerx - 8, box.y + 2, 16, 14))
    pygame.draw.line(surf, (80, 80, 75), (box.centerx - 4, box.centery), (box.centerx + 4, box.centery), 1)


def _draw_cage(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surf, (90, 90, 95), box.inflate(-2, -4), 2)
    for i in range(4):
        x = box.x + 4 + i * (box.w // 5)
        pygame.draw.line(surf, (70, 70, 75), (x, box.y + 4), (x, box.bottom - 4), 1)


def _draw_chain(surf: pygame.Surface, box: pygame.Rect) -> None:
    for i in range(5):
        pygame.draw.ellipse(
            surf,
            (140, 140, 150),
            (box.centerx - 4, box.y + 4 + i * 6, 8, 8),
            1,
        )


def _draw_sun_symbol(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.circle(surf, (210, 170, 60), box.center, max(5, box.w // 5))
    for ang in range(0, 360, 45):
        rad = math.radians(ang)
        x2 = box.centerx + int(math.cos(rad) * box.w // 3)
        y2 = box.centery + int(math.sin(rad) * box.h // 3)
        pygame.draw.line(surf, (230, 200, 90), box.center, (x2, y2), 2)


def _draw_doll(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.circle(surf, (230, 200, 170), (box.centerx, box.y + 8), 5)
    pygame.draw.rect(surf, (160, 60, 80), (box.centerx - 5, box.y + 12, 10, 14))
    pygame.draw.line(surf, (230, 200, 170), (box.centerx - 6, box.y + 14), (box.centerx - 10, box.y + 22), 2)
    pygame.draw.line(surf, (230, 200, 170), (box.centerx + 6, box.y + 14), (box.centerx + 10, box.y + 22), 2)


def _draw_rot(surf: pygame.Surface, box: pygame.Rect) -> None:
    for i in range(6):
        pygame.draw.circle(
            surf,
            (60, 80, 40),
            (box.x + 6 + (i * 9) % (box.w - 6), box.y + 8 + (i * 7) % (box.h - 8)),
            3 + i % 3,
        )


def _draw_gate(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surf, (70, 70, 75), box.inflate(-2, -4), 2)
    for i in range(5):
        x = box.x + 3 + i * (box.w // 5)
        pygame.draw.line(surf, (90, 90, 95), (x, box.y + 2), (x, box.bottom - 2), 1)
        pygame.draw.polygon(surf, (90, 90, 95), [(x, box.y + 2), (x - 2, box.y + 8), (x + 2, box.y + 8)])


def _draw_generic_prop(surf: pygame.Surface, box: pygame.Rect) -> None:
    pygame.draw.rect(surf, (110, 90, 70), box.inflate(-4, -6))
    pygame.draw.rect(surf, (50, 40, 30), box.inflate(-4, -6), 1)
    pygame.draw.line(surf, (140, 120, 95), (box.x + 4, box.y + 6), (box.right - 4, box.y + 6), 1)
