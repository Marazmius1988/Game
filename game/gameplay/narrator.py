"""Dungeon Master narrator — story voice from the CoS table structure."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from typing import TYPE_CHECKING, Any

import pygame

from game import config
from game.gfx.fonts import get_font

if TYPE_CHECKING:
    from game.gameplay.party import PartyState


@dataclass(frozen=True)
class GmIntroPage:
    title: str
    gm: str


@dataclass
class NarratorState:
    """Runtime GM line + which story beats already fired."""

    seen_beats: set[str] = field(default_factory=set)
    line: str = ""
    sticky_until: float = 0.0  # seconds to keep line before auto-refresh


@lru_cache(maxsize=1)
def load_gm() -> dict[str, Any]:
    path = config.DATA_DIR / "game_master.json"
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def gm_enabled() -> bool:
    return bool(load_gm().get("enabled", True))


def gm_name() -> str:
    return str(load_gm().get("name", "Мастер"))


def gm_intro_pages() -> tuple[GmIntroPage, ...]:
    raw = load_gm().get("intro_pages") or []
    pages = []
    for page in raw:
        text = str(page.get("gm") or "").strip()
        if text:
            pages.append(GmIntroPage(title=str(page.get("title", "")), gm=text))
    return tuple(pages)


def _match(when: dict[str, Any], *, location_id: str, interior_id: str, party: "PartyState") -> bool:
    if "location_id" in when and when["location_id"] != location_id:
        return False
    if "flag" in when and not party.flag(when["flag"]):
        return False
    if "quest_active" in when and not party.quests.is_active(when["quest_active"]):
        return False
    if "quest_done" in when and not party.quests.is_done(when["quest_done"]):
        return False
    if "interior_prefix" in when:
        prefix = when["interior_prefix"]
        if not interior_id.startswith(prefix):
            return False
    if "interior_id" in when and when["interior_id"] != interior_id:
        return False
    return True


def refresh_narrator(
    party: "PartyState",
    *,
    location_id: str,
    interior_id: str = "",
    force: bool = False,
) -> str:
    """Pick the best GM beat for the current story state."""
    if not gm_enabled():
        party.narrator.line = ""
        return ""
    narr = party.narrator
    beats = load_gm().get("beats") or []
    chosen = None
    for beat in beats:
        bid = beat.get("id", "")
        if beat.get("once", True) and bid in narr.seen_beats:
            continue
        when = beat.get("when") or {}
        if _match(when, location_id=location_id, interior_id=interior_id, party=party):
            chosen = beat
            break
    if chosen is None:
        if force:
            narr.line = narr.line
        return narr.line
    bid = chosen["id"]
    text = str(chosen.get("text", "")).strip()
    if bid not in narr.seen_beats:
        narr.seen_beats.add(bid)
    narr.line = text
    narr.sticky_until = 8.0
    return narr.line


def tick_narrator(party: "PartyState", dt: float) -> None:
    if party.narrator.sticky_until > 0:
        party.narrator.sticky_until = max(0.0, party.narrator.sticky_until - dt)


def draw_gm_bar(surface: pygame.Surface, party: "PartyState | None", text: str | None = None) -> None:
    """Bottom-of-screen Dungeon Master strip."""
    if not gm_enabled():
        return
    line = (text if text is not None else (party.narrator.line if party else "")).strip()
    if not line:
        return
    font = get_font("consolas", 15)
    name_font = get_font("consolas", 14)
    pad = 16
    bar_h = 96
    bar = pygame.Surface((surface.get_width(), bar_h), pygame.SRCALPHA)
    bar.fill((8, 8, 12, 220))
    surface.blit(bar, (0, surface.get_height() - bar_h))
    pygame.draw.line(
        surface,
        config.COLOR_ACCENT,
        (0, surface.get_height() - bar_h),
        (surface.get_width(), surface.get_height() - bar_h),
        2,
    )
    label = name_font.render(f"— {gm_name()} —", True, config.COLOR_ACCENT)
    surface.blit(label, (pad, surface.get_height() - bar_h + 8))
    y = surface.get_height() - bar_h + 30
    max_w = surface.get_width() - pad * 2
    for wrapped in _wrap(font, line, max_w):
        surface.blit(font.render(wrapped, True, config.COLOR_TEXT), (pad, y))
        y += 18


def _wrap(font: pygame.font.Font, text: str, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        test = f"{current} {word}"
        if font.size(test)[0] <= max_width:
            current = test
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines
