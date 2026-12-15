"""Compact party roster overlay for World / Interior scenes."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from game.gfx.fonts import get_font

if TYPE_CHECKING:
    from game.characters.stats import CharacterSheet
    from game.gameplay.party import PartyState


def draw_party_roster(
    surface: pygame.Surface,
    party: "PartyState",
    lead: "CharacterSheet",
    *,
    x: int | None = None,
    y: int = 12,
) -> int:
    """
    Draw lead + companions HP lines (top-right by default).
    Skips drawing when the party is solo (lead only) to keep HUD quiet.
    """
    if not party.companions:
        return y
    font = get_font("consolas", 14)
    lines = ["Отряд"] + party.roster_lines(lead)
    rendered = [font.render(line, True, (200, 190, 170) if i else (160, 150, 130)) for i, line in enumerate(lines)]
    pad = 6
    width = max(s.get_width() for s in rendered) + pad * 2
    height = len(rendered) * 15 + pad * 2
    panel = pygame.Surface((width, height), pygame.SRCALPHA)
    panel.fill((8, 8, 12, 200))
    if x is None:
        x = surface.get_width() - width - 16
    cy = pad
    for surf in rendered:
        panel.blit(surf, (pad, cy))
        cy += 15
    surface.blit(panel, (x, y))
    return y + height
