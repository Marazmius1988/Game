"""
Collision-aware nameplates for map NPCs / props.

Labels get a dark pill background and are nudged apart when anchors are close,
so names like «Роза» / «Торн» stay readable.
"""

from __future__ import annotations

from dataclasses import dataclass

import pygame

from game.gfx.fonts import get_font


@dataclass
class Nameplate:
    text: str
    anchor_x: float  # world or screen feet/mid point
    anchor_y: float  # preferred top of sprite
    color: tuple[int, int, int] = (235, 230, 220)


def _pill(
    font: pygame.font.Font,
    text: str,
    color: tuple[int, int, int],
) -> pygame.Surface:
    label = font.render(text[:18], True, color)
    pad_x, pad_y = 5, 2
    bg = pygame.Surface(
        (label.get_width() + pad_x * 2, label.get_height() + pad_y * 2),
        pygame.SRCALPHA,
    )
    bg.fill((8, 8, 12, 200))
    pygame.draw.rect(bg, (40, 38, 48), bg.get_rect(), 1)
    bg.blit(label, (pad_x, pad_y))
    return bg


def layout_nameplates(
    plates: list[Nameplate],
    *,
    font: pygame.font.Font | None = None,
    max_passes: int = 12,
    gap: int = 3,
) -> list[tuple[pygame.Surface, pygame.Rect]]:
    """
    Build pill surfaces and resolve overlaps by shifting up / sideways.
    Returns (surface, dest_rect) in the same coordinate space as anchors.
    """
    font = font or get_font("consolas", 12)
    items: list[tuple[pygame.Surface, pygame.Rect]] = []
    for p in plates:
        surf = _pill(font, p.text, p.color)
        # Center horizontally on anchor; sit just above anchor_y
        rect = surf.get_rect(midbottom=(int(p.anchor_x), int(p.anchor_y) - 2))
        items.append((surf, rect))

    for _ in range(max_passes):
        moved = False
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a_surf, a = items[i]
                b_surf, b = items[j]
                if not a.colliderect(b.inflate(gap, gap)):
                    continue
                moved = True
                # Push the rightmost / higher index up; alternate sideways if stacked tall
                if a.centery <= b.centery:
                    upper, lower = i, j
                else:
                    upper, lower = j, i
                u_surf, u = items[upper]
                l_surf, l = items[lower]
                # Prefer vertical separation first
                u.bottom = l.top - gap
                # If still overlapping horizontally a lot, nudge sideways from anchors
                if u.colliderect(l.inflate(gap, gap)):
                    if u.centerx <= l.centerx:
                        u.right = l.left - gap
                    else:
                        u.left = l.right + gap
                items[upper] = (u_surf, u)
                items[lower] = (l_surf, l)
        if not moved:
            break
    return items


def draw_nameplates(
    surface: pygame.Surface,
    plates: list[Nameplate],
    *,
    camera_x: float = 0.0,
    camera_y: float = 0.0,
    font: pygame.font.Font | None = None,
) -> None:
    """Draw world-space nameplates with camera offset and de-overlap."""
    if not plates:
        return
    screen_plates = [
        Nameplate(
            text=p.text,
            anchor_x=p.anchor_x - camera_x,
            anchor_y=p.anchor_y - camera_y,
            color=p.color,
        )
        for p in plates
    ]
    for surf, rect in layout_nameplates(screen_plates, font=font):
        surface.blit(surf, rect)
