"""Opaque text panels; optional wrap so columns fit letterbox gutters."""

from __future__ import annotations

import pygame


def wrap_text(font: pygame.font.Font, text: str, max_width: int) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    if max_width <= 0 or font.size(text)[0] <= max_width:
        return [text]
    words = text.split()
    if not words:
        return [text]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        test = f"{current} {word}"
        if font.size(test)[0] <= max_width:
            current = test
        else:
            lines.append(current)
            current = word
            # Hard-break overlong tokens
            while font.size(current)[0] > max_width and len(current) > 1:
                # binary-ish chop
                cut = max(1, len(current) * max_width // max(1, font.size(current)[0]))
                lines.append(current[:cut])
                current = current[cut:]
    lines.append(current)
    return lines


def blit_panel_lines(
    surface: pygame.Surface,
    lines: list[tuple[pygame.Surface, tuple[int, int, int] | None]],
    *,
    x: int = 12,
    y: int = 10,
    pad: int = 6,
    gap: int = 4,
    bg: tuple[int, int, int, int] = (8, 8, 12, 200),
    max_width: int | None = None,
) -> int:
    """
    Draw stacked HUD lines inside one shared panel.
    Each entry is (rendered_surface, unused color slot).
    If max_width is set and a line is wider, it is still blitted (prefer blit_text_panel).
    Returns the y just below the panel.
    """
    rendered = [s for s, _ in lines if s is not None]
    if not rendered:
        return y
    width = max(s.get_width() for s in rendered) + pad * 2
    if max_width is not None:
        width = min(width, max_width + pad * 2)
    height = sum(s.get_height() for s in rendered) + gap * (len(rendered) - 1) + pad * 2
    panel = pygame.Surface((width, height), pygame.SRCALPHA)
    panel.fill(bg)
    cy = pad
    for surf in rendered:
        panel.blit(surf, (pad, cy))
        cy += surf.get_height() + gap
    surface.blit(panel, (x, y))
    return y + height


def blit_text_panel(
    surface: pygame.Surface,
    font: pygame.font.Font,
    lines: list[tuple[str, tuple[int, int, int]]],
    *,
    x: int = 12,
    y: int = 10,
    max_width: int = 400,
    pad: int = 8,
    gap: int = 3,
    bg: tuple[int, int, int, int] = (8, 8, 12, 210),
) -> int:
    """
    Render + wrap string lines into a panel that fits ``max_width``.
    Returns y just below the panel.
    """
    rendered: list[pygame.Surface] = []
    inner_w = max(40, max_width - pad * 2)
    for text, color in lines:
        if not text:
            continue
        for part in wrap_text(font, text, inner_w):
            rendered.append(font.render(part, True, color))
    if not rendered:
        return y
    width = min(max_width, max(s.get_width() for s in rendered) + pad * 2)
    height = sum(s.get_height() for s in rendered) + gap * (len(rendered) - 1) + pad * 2
    panel = pygame.Surface((width, height), pygame.SRCALPHA)
    panel.fill(bg)
    cy = pad
    for surf in rendered:
        panel.blit(surf, (pad, cy))
        cy += surf.get_height() + gap
    surface.blit(panel, (x, y))
    return y + height
