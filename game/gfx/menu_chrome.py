"""
Shared chrome for the start menu: full-screen backdrop + gold outlined text.

Backdrop: assets/menu_backdrop.jpg (gothic castle / graveyard).
"""

from __future__ import annotations

from functools import lru_cache

import pygame

from game import config

# Left column for title + menu items (castle art stays visible on the right)
MENU_LEFT_X = 56
MENU_TOP_Y = 64
GOLD = (212, 175, 55)
GOLD_HOT = (255, 220, 120)
GOLD_DIM = (160, 130, 48)
OUTLINE = (0, 0, 0)


@lru_cache(maxsize=4)
def _scaled_backdrop(width: int, height: int) -> pygame.Surface:
    path = config.ASSETS_DIR / "menu_backdrop.jpg"
    if not path.is_file():
        # Fallback flat night if asset missing
        surf = pygame.Surface((width, height))
        surf.fill((12, 16, 28))
        return surf
    raw = pygame.image.load(str(path)).convert()
    rw, rh = raw.get_size()
    # Cover-scale (fill window, crop overflow)
    scale = max(width / max(1, rw), height / max(1, rh))
    nw, nh = max(1, int(rw * scale)), max(1, int(rh * scale))
    scaled = pygame.transform.smoothscale(raw, (nw, nh))
    x = (nw - width) // 2
    y = (nh - height) // 2
    return scaled.subsurface(pygame.Rect(x, y, width, height)).copy()


def blit_menu_backdrop(surface: pygame.Surface) -> None:
    """Fill the window with the menu art (boot, intro, character create)."""
    bg = _scaled_backdrop(surface.get_width(), surface.get_height())
    surface.blit(bg, (0, 0))
    # Soft dark veil on the left so gold text stays readable over tombstones
    veil = pygame.Surface((min(520, surface.get_width() // 2 + 40), surface.get_height()), pygame.SRCALPHA)
    for i in range(veil.get_width()):
        a = int(150 * (1.0 - i / max(1, veil.get_width())))
        pygame.draw.line(veil, (0, 0, 0, a), (i, 0), (i, veil.get_height()))
    surface.blit(veil, (0, 0))


def render_outlined_text(
    font: pygame.font.Font,
    text: str,
    *,
    fill: tuple[int, int, int] = GOLD,
    outline: tuple[int, int, int] = OUTLINE,
    outline_width: int = 2,
) -> pygame.Surface:
    """Gold (or any fill) glyphs with a solid black pixel outline."""
    base = font.render(text, True, fill)
    ow = outline_width
    w, h = base.get_size()
    surf = pygame.Surface((w + ow * 2, h + ow * 2), pygame.SRCALPHA)
    shadow = font.render(text, True, outline)
    for dx in range(-ow, ow + 1):
        for dy in range(-ow, ow + 1):
            if dx == 0 and dy == 0:
                continue
            if abs(dx) == ow or abs(dy) == ow or (abs(dx) + abs(dy) <= ow + 1):
                surf.blit(shadow, (ow + dx, ow + dy))
    surf.blit(base, (ow, ow))
    return surf


def menu_item_color(*, selected: bool, muted: bool = False) -> tuple[int, int, int]:
    if selected:
        return GOLD_HOT
    if muted:
        return GOLD_DIM
    return GOLD
