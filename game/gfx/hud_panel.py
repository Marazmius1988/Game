"""Opaque text panels; wrap + optional vertical scroll for letterbox gutters."""

from __future__ import annotations

from dataclasses import dataclass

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
            while font.size(current)[0] > max_width and len(current) > 1:
                cut = max(1, len(current) * max_width // max(1, font.size(current)[0]))
                lines.append(current[:cut])
                current = current[cut:]
    lines.append(current)
    return lines


@dataclass(frozen=True)
class PanelDrawResult:
    bottom_y: int
    content_height: int
    visible_height: int
    max_scroll: int
    scrolled: bool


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
    max_height: int | None = None,
    scroll_y: int = 0,
    pad: int = 8,
    gap: int = 3,
    bg: tuple[int, int, int, int] = (8, 8, 12, 210),
) -> PanelDrawResult:
    """
    Render + wrap string lines into a panel that fits ``max_width``.
    If ``max_height`` is set and content is taller, clip and offset by ``scroll_y``.
    """
    rendered: list[pygame.Surface] = []
    inner_w = max(40, max_width - pad * 2)
    for text, color in lines:
        if not text:
            continue
        for part in wrap_text(font, text, inner_w):
            rendered.append(font.render(part, True, color))
    if not rendered:
        return PanelDrawResult(y, 0, 0, 0, False)

    content_h = sum(s.get_height() for s in rendered) + gap * (len(rendered) - 1)
    width = min(max_width, max(s.get_width() for s in rendered) + pad * 2)
    full_h = content_h + pad * 2
    scrolled = False
    max_scroll = 0
    visible_inner = content_h
    scroll = max(0, scroll_y)

    if max_height is not None and full_h > max_height:
        scrolled = True
        panel_h = max(pad * 2 + 12, max_height)
        visible_inner = max(1, panel_h - pad * 2)
        max_scroll = max(0, content_h - visible_inner)
        scroll = min(scroll, max_scroll)
        panel = pygame.Surface((width, panel_h), pygame.SRCALPHA)
        panel.fill(bg)
        content = pygame.Surface((max(1, width - pad * 2), content_h), pygame.SRCALPHA)
        cy = 0
        for surf in rendered:
            content.blit(surf, (0, cy))
            cy += surf.get_height() + gap
        panel.blit(
            content,
            (pad, pad),
            area=pygame.Rect(0, scroll, content.get_width(), visible_inner),
        )
        # Scroll cues
        cue = pygame.font.SysFont("consolas", max(10, font.get_height() - 4))
        if scroll > 0:
            tip = cue.render("▲ PgUp/колёсико", True, (160, 150, 120))
            panel.blit(tip, (pad, 2))
        if scroll < max_scroll:
            tip = cue.render("▼ PgDn/колёсико", True, (160, 150, 120))
            panel.blit(tip, (pad, panel_h - tip.get_height() - 2))
        surface.blit(panel, (x, y))
        return PanelDrawResult(y + panel_h, content_h, visible_inner, max_scroll, True)

    panel = pygame.Surface((width, full_h), pygame.SRCALPHA)
    panel.fill(bg)
    cy = pad
    for surf in rendered:
        panel.blit(surf, (pad, cy))
        cy += surf.get_height() + gap
    surface.blit(panel, (x, y))
    return PanelDrawResult(y + full_h, content_h, content_h, 0, False)
