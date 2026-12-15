"""Load companion templates — prefers data/characters.json cast entries."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from game import config
from game.characters.stats import AbilityScores, CharacterSheet
from game.gameplay.characters_catalog import sheet_from_character, try_get_character


@lru_cache(maxsize=1)
def _raw() -> dict[str, dict[str, Any]]:
    path = config.DATA_DIR / "companions.json"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    return {str(k): dict(v) for k, v in data.items()}


def companion_ids() -> list[str]:
    ids = set(_raw().keys())
    # Cast companions from characters.json
    from game.gameplay.characters_catalog import character_ids, get_character

    for cid in character_ids():
        if get_character(cid).role == "companion":
            ids.add(cid)
    return sorted(ids)


def sheet_from_companion(companion_id: str) -> CharacterSheet:
    """Build a fresh CharacterSheet for a recruitable companion."""
    if try_get_character(companion_id) is not None:
        sheet = sheet_from_character(companion_id)
        if not sheet.companion_id:
            sheet.companion_id = companion_id
        return sheet
    raw = _raw().get(companion_id)
    if raw is None:
        raise KeyError(f"Unknown companion: {companion_id}")
    ab = raw.get("abilities") or {}
    color = raw.get("color") or (120, 140, 180)
    actions = [str(a) for a in (raw.get("combat_actions") or [])]
    return CharacterSheet(
        name=str(raw.get("name", companion_id)),
        level=int(raw.get("level", 1)),
        race_id=str(raw.get("race_id", "")),
        class_id=str(raw.get("class_id", "")),
        race_name=str(raw.get("race_name", "")),
        class_name=str(raw.get("class_name", "")),
        abilities=AbilityScores(
            **{k: int(ab.get(k, 10)) for k in ("str", "dex", "con", "int", "wis", "cha")}
        ),
        max_hp=int(raw.get("max_hp", 10)),
        hp=int(raw.get("hp", raw.get("max_hp", 10))),
        armor_class=int(raw.get("armor_class", 10)),
        attack_ability=str(raw.get("attack_ability", "str")),
        hit_die=int(raw.get("hit_die", 8)),
        speed_tiles=float(raw.get("speed_tiles", 1.0)),
        color=tuple(int(c) for c in color),  # type: ignore[arg-type]
        equipped_weapon_id=str(raw.get("equipped_weapon_id", "")),
        companion_id=companion_id,
        combat_action_ids=actions,
    )
