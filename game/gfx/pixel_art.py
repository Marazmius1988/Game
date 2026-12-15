"""
Barovian pixel-art toolkit: gothic palette, 1px outline, shading, NN scale.

All art stays procedural — no PNG assets. Work in a small grid (24 or 32),
then scale with nearest-neighbour for crisp indie pixels.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Iterable

import pygame

Color = tuple[int, int, int]
ColorA = tuple[int, int, int, int]

# —— Gothic Barovia palette ——
PALETTE: dict[str, Color] = {
    # slate / cold
    "void": (12, 12, 16),
    "outline": (18, 16, 22),
    "slate_deep": (32, 36, 48),
    "slate": (48, 54, 68),
    "slate_mid": (68, 76, 92),
    "slate_lit": (96, 108, 124),
    "mist": (120, 132, 148),
    "mist_lit": (168, 180, 196),
    # blues
    "navy": (28, 36, 58),
    "indigo": (42, 52, 86),
    "steel": (70, 90, 130),
    # moss / forest
    "moss_deep": (28, 42, 28),
    "moss": (42, 62, 40),
    "moss_lit": (62, 88, 52),
    "leaf": (78, 108, 58),
    # blood / wine
    "wine_deep": (48, 18, 28),
    "wine": (96, 28, 42),
    "wine_lit": (140, 48, 62),
    "rose": (170, 70, 90),
    # amber / fire
    "ember_deep": (90, 36, 18),
    "ember": (180, 78, 28),
    "amber": (220, 140, 48),
    "flame": (255, 200, 90),
    "spark": (255, 240, 180),
    # wood / earth
    "wood_deep": (42, 28, 20),
    "wood": (72, 48, 32),
    "wood_lit": (110, 78, 48),
    "plank": (92, 64, 42),
    "dirt": (62, 52, 40),
    "cobble": (78, 72, 64),
    "cobble_lit": (110, 104, 92),
    # stone
    "stone_deep": (58, 56, 54),
    "stone": (98, 96, 90),
    "stone_lit": (140, 136, 128),
    # flesh / hair defaults
    "skin": (210, 168, 130),
    "skin_shade": (170, 120, 90),
    "hair": (48, 36, 30),
    "bone": (220, 210, 190),
    "metal": (150, 155, 170),
    "metal_lit": (210, 215, 230),
    "gold": (200, 170, 70),
}


def shade(c: Color, d: int) -> Color:
    return (
        max(0, min(255, c[0] + d)),
        max(0, min(255, c[1] + d)),
        max(0, min(255, c[2] + d)),
    )


def with_alpha(c: Color, a: int) -> ColorA:
    return (c[0], c[1], c[2], max(0, min(255, a)))


def canvas(w: int, h: int) -> pygame.Surface:
    return pygame.Surface((w, h), pygame.SRCALPHA)


def put(surf: pygame.Surface, x: int, y: int, c: Color | ColorA) -> None:
    if 0 <= x < surf.get_width() and 0 <= y < surf.get_height():
        if len(c) == 3:
            surf.set_at((x, y), (*c, 255))
        else:
            surf.set_at((x, y), c)


def fill_rect(surf: pygame.Surface, x: int, y: int, w: int, h: int, c: Color | ColorA) -> None:
    if w <= 0 or h <= 0:
        return
    if len(c) == 3:
        pygame.draw.rect(surf, (*c, 255), (x, y, w, h))
    else:
        pygame.draw.rect(surf, c, (x, y, w, h))


def fill_rect_shaded(
    surf: pygame.Surface,
    x: int,
    y: int,
    w: int,
    h: int,
    c: Color,
    *,
    lit: bool = True,
) -> None:
    """Block with top-left highlight and bottom shade (pixel depth)."""
    fill_rect(surf, x, y, w, h, c)
    if not lit or w < 2 or h < 2:
        return
    fill_rect(surf, x, y, w, 1, shade(c, 28))
    fill_rect(surf, x, y + h - 1, w, 1, shade(c, -30))
    if w >= 3:
        fill_rect(surf, x, y + 1, 1, max(1, h - 2), shade(c, 12))


def blit_pixels(surf: pygame.Surface, ox: int, oy: int, rows: Iterable[str], mapping: dict[str, Color | ColorA]) -> None:
    """Draw a tiny ASCII sprite: each char maps to a color; space/`.` = skip."""
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch in {" ", "."}:
                continue
            col = mapping.get(ch)
            if col is not None:
                put(surf, ox + i, oy + j, col)


@lru_cache(maxsize=2048)
def scale_nn(key: tuple[int, int, bytes], factor: int) -> pygame.Surface:
    """Nearest-neighbour scale from a serialized SRCALPHA surface."""
    w, h, raw = key
    src = pygame.image.frombuffer(raw, (w, h), "RGBA").convert_alpha()
    if factor <= 1:
        return src.copy()
    return pygame.transform.scale(src, (w * factor, h * factor))


def scale_surface(surf: pygame.Surface, factor: int) -> pygame.Surface:
    if factor <= 1:
        return surf.copy()
    # Cache via raw bytes (surfaces aren't hashable)
    raw = pygame.image.tobytes(surf, "RGBA")
    return scale_nn((surf.get_width(), surf.get_height(), raw), factor).copy()


def add_outline(surf: pygame.Surface, color: Color | None = None) -> pygame.Surface:
    """1px dark outline around any opaque pixel (classic indie silhouette)."""
    outline = color or PALETTE["outline"]
    w, h = surf.get_size()
    out = canvas(w + 2, h + 2)
    # stamp opaque neighbours
    for y in range(h):
        for x in range(w):
            px = surf.get_at((x, y))
            if px.a < 16:
                continue
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nx, ny = x + dx + 1, y + dy + 1
                # only paint outline where destination is empty so far
                if out.get_at((nx, ny)).a == 0:
                    put(out, nx, ny, outline)
    out.blit(surf, (1, 1))
    return out


def add_drop_shadow(surf: pygame.Surface, *, dy: int = 1, alpha: int = 90) -> pygame.Surface:
    """Soft elliptical foot shadow baked under the sprite."""
    w, h = surf.get_size()
    out = canvas(w, h + max(2, dy + 2))
    shadow = canvas(w, 4)
    pygame.draw.ellipse(shadow, (0, 0, 0, alpha), (2, 0, max(4, w - 4), 4))
    out.blit(shadow, (0, h - 2 + dy))
    out.blit(surf, (0, 0))
    return out


def apply_top_left_highlight(surf: pygame.Surface, strength: int = 18) -> pygame.Surface:
    """Lighten opaque pixels that have empty NW neighbour (rim light)."""
    w, h = surf.get_size()
    out = surf.copy()
    for y in range(h):
        for x in range(w):
            px = surf.get_at((x, y))
            if px.a < 16:
                continue
            nx, ny = x - 1, y - 1
            edge = nx < 0 or ny < 0 or surf.get_at((nx, ny)).a < 16
            if edge:
                put(out, x, y, shade((px.r, px.g, px.b), strength) + (px.a,))
    return out


def finish_sprite(surf: pygame.Surface, *, outline: bool = True, shadow: bool = False, highlight: bool = True) -> pygame.Surface:
    """Pipeline: optional rim → outline → optional foot shadow."""
    art = surf
    if highlight:
        art = apply_top_left_highlight(art)
    if outline:
        art = add_outline(art)
    if shadow:
        art = add_drop_shadow(art)
    return art


def flash_tint(surf: pygame.Surface, color: Color, amount: float = 0.65) -> pygame.Surface:
    """Hurt/hit flash — blend opaque pixels toward color."""
    out = surf.copy()
    w, h = out.get_size()
    cr, cg, cb = color
    for y in range(h):
        for x in range(w):
            px = out.get_at((x, y))
            if px.a < 16:
                continue
            r = int(px.r * (1 - amount) + cr * amount)
            g = int(px.g * (1 - amount) + cg * amount)
            b = int(px.b * (1 - amount) + cb * amount)
            out.set_at((x, y), (r, g, b, px.a))
    return out


def portrait_frame(body: pygame.Surface, size: int = 32) -> pygame.Surface:
    """Crop/pad a character sprite into a square bust for dialogue/inspector."""
    bust = canvas(size, size)
    # gothic panel bg
    fill_rect(bust, 0, 0, size, size, PALETTE["navy"])
    fill_rect(bust, 1, 1, size - 2, size - 2, PALETTE["slate_deep"])
    # center upper body
    bw, bh = body.get_size()
    scale = max(1, size // 14)
    scaled = scale_surface(body, 1) if scale == 1 else body
    # Prefer head region: blit so head sits in upper half
    dest = scaled.get_rect(midtop=(size // 2, 2))
    if dest.width > size - 4:
        dest.midtop = (size // 2, 2)
    bust.blit(scaled, dest)
    pygame.draw.rect(bust, PALETTE["wine"], (0, 0, size, size), 1)
    pygame.draw.rect(bust, PALETTE["gold"], (1, 1, size - 2, size - 2), 1)
    return bust
