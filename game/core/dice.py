"""Dice helpers for simplified D&D resolution."""

from __future__ import annotations

import random
import re
from typing import Iterable


_DICE_RE = re.compile(r"^\s*(\d*)d(\d+)([+-]\d+)?\s*$", re.IGNORECASE)


def roll(sides: int, rng: random.Random | None = None) -> int:
    r = rng or random
    return r.randint(1, sides)


def roll_n(n: int, sides: int, rng: random.Random | None = None) -> list[int]:
    return [roll(sides, rng) for _ in range(n)]


def ability_modifier(score: int) -> int:
    """D&D-style modifier: (score - 10) // 2."""
    return (score - 10) // 2


def parse_dice(expr: str) -> tuple[int, int, int]:
    """Parse NdM+K → (n, sides, modifier). Example: '2d6+3' → (2, 6, 3)."""
    match = _DICE_RE.match(expr)
    if not match:
        raise ValueError(f"Invalid dice expression: {expr!r}")
    n = int(match.group(1) or "1")
    sides = int(match.group(2))
    mod = int(match.group(3) or "0")
    return n, sides, mod


def roll_expr(expr: str, rng: random.Random | None = None) -> int:
    n, sides, mod = parse_dice(expr)
    return sum(roll_n(n, sides, rng)) + mod


def d20_check(modifier: int = 0, dc: int = 10, rng: random.Random | None = None) -> dict:
    """
    Simplified check: d20 + modifier vs DC.
    Natural 20 / 1 flagged; no advantage/disadvantage yet.
    """
    raw = roll(20, rng)
    total = raw + modifier
    return {
        "raw": raw,
        "modifier": modifier,
        "total": total,
        "dc": dc,
        "success": total >= dc,
        "critical": raw == 20,
        "fumble": raw == 1,
    }


def sum_rolls(rolls: Iterable[int]) -> int:
    return sum(rolls)
