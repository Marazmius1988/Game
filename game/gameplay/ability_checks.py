"""Adventure-layer d20 ability checks (no combat_engine dependency)."""

from __future__ import annotations

import random
from dataclasses import dataclass

from game.characters.stats import CharacterSheet
from game.core.dice import ability_modifier, roll


ABILITY_KEYS = ("str", "dex", "con", "int", "wis", "cha")


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    total: int
    d20: int
    modifier: int
    dc: int
    ability: str
    detail: str


def _score(sheet: CharacterSheet, ability: str) -> int:
    key = ability.lower().strip()
    ab = sheet.abilities
    return int(getattr(ab, key, 10))


def ability_check(
    sheet: CharacterSheet,
    ability: str,
    dc: int,
    *,
    rng: random.Random | None = None,
) -> CheckResult:
    """
    Roll ``d20 + mod`` vs DC.

    ``ability`` may be a single key (``cha``) or ``cha|wis`` / ``cha_or_wis``
    to use the better of the listed modifiers.
    """
    raw = ability.lower().strip().replace(" ", "")
    if raw in {"cha|wis", "cha_or_wis", "wis|cha", "wis_or_cha"}:
        keys = ("cha", "wis")
    elif "|" in raw:
        keys = tuple(k for k in raw.split("|") if k in ABILITY_KEYS)
    else:
        keys = (raw,)
    if not keys:
        keys = ("cha",)

    best_key = keys[0]
    best_mod = ability_modifier(_score(sheet, best_key))
    for key in keys[1:]:
        mod = ability_modifier(_score(sheet, key))
        if mod > best_mod:
            best_mod = mod
            best_key = key

    r = rng or random.Random()
    d20 = roll(20, r)
    total = d20 + best_mod
    ok = total >= dc
    detail = f"Проверка {best_key.upper()}: {d20}{best_mod:+d} = {total} vs DC {dc} — {'успех' if ok else 'провал'}."
    return CheckResult(
        ok=ok,
        total=total,
        d20=d20,
        modifier=best_mod,
        dc=dc,
        ability=best_key,
        detail=detail,
    )
