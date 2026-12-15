"""Simple opaque text panels so HUD lines never stack illegibly."""

from __future__ import annotations

import pygame


def blit_panel_lines(
    surface: pygame.Surface,
    lines: list[tuple[pygame.Surface, tuple[int, int, int] | None]],
    *,
    x: int = 12,
    y: int = 10,
    pad: int = 6,
    gap: int = 4,
    bg: tuple[int, int, int, int] = (8, 8, 12, 200),
) -> int:
    """
    Draw stacked HUD lines inside one shared panel.
    Each entry is (rendered_surface, optional override bg ignored — color is in the surface).
    Returns the y just below the panel.
    """
    rendered = [s for s, _ in lines if s is not None]
    if not rendered:
        return y
    width = max(s.get_width() for s in rendered) + pad * 2
    height = sum(s.get_height() for s in rendered) + gap * (len(rendered) - 1) + pad * 2
    panel = pygame.Surface((width, height), pygame.SRCALPHA)
    panel.fill(bg)
    cy = pad
    for surf in rendered:
        panel.blit(surf, (pad, cy))
        cy += surf.get_height() + gap
    surface.blit(panel, (x, y))
    return y + height
