"""Build immersive intro pages — prefers Game Master narration."""

from __future__ import annotations

from dataclasses import dataclass

from game.campaign.loader import CampaignData, load_campaign
from game.gameplay.narrator import gm_enabled, gm_intro_pages


@dataclass(frozen=True)
class IntroPage:
    title: str
    lines: tuple[str, ...]
    gm: str = ""


def build_intro_pages(camp: CampaignData | None = None) -> tuple[IntroPage, ...]:
    """Literary / GM pages — no rules or controls."""
    if gm_enabled():
        pages = gm_intro_pages()
        if pages:
            return tuple(IntroPage(title=p.title, lines=(), gm=p.gm) for p in pages)

    camp = camp or load_campaign()
    intro = camp.raw.get("intro", {})
    by_hook = intro.get("by_hook", {})
    raw_pages = by_hook.get(camp.start_hook_id)
    if not raw_pages:
        hook = next(
            (h for h in camp.raw.get("hooks", []) if h.get("id") == camp.start_hook_id),
            {},
        )
        lines = tuple(hook.get("intro_lines") or [hook.get("summary", camp.setting)])
        return (IntroPage(camp.title, lines, gm=" ".join(lines)),)

    pages: list[IntroPage] = []
    for page in raw_pages:
        lines = tuple(line for line in page.get("lines", []) if line)
        if lines:
            pages.append(
                IntroPage(
                    title=str(page.get("title", camp.title)),
                    lines=lines,
                    gm=" ".join(lines),
                )
            )
    return tuple(pages)


def intro_enabled(camp: CampaignData | None = None) -> bool:
    camp = camp or load_campaign()
    if gm_enabled() and gm_intro_pages():
        return True
    return bool(camp.raw.get("intro", {}).get("enabled", True))
