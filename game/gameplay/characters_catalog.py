"""Scenario cast: race/class/abilities/appearance from data/characters.json."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from game import config
from game.characters.stats import AbilityScores, CharacterSheet


@dataclass(frozen=True)
class AppearanceDef:
    skin: tuple[int, int, int]
    hair: tuple[int, int, int]
    outfit: tuple[int, int, int]
    features: tuple[str, ...] = ()


@dataclass(frozen=True)
class CharacterDef:
    id: str
    name: str
    race_id: str
    class_id: str
    role: str = "npc"
    level: int = 1
    max_hp: int = 10
    hp: int = 10
    armor_class: int = 10
    attack_ability: str = "str"
    abilities: dict[str, int] = field(default_factory=dict)
    equipped_weapon_id: str = ""
    combat_actions: tuple[str, ...] = ()
    appearance: AppearanceDef | None = None
    blurb: str = ""
    color: tuple[int, int, int] = (120, 140, 180)


def _color(raw: Any, default: tuple[int, int, int]) -> tuple[int, int, int]:
    if not raw or len(raw) < 3:
        return default
    return int(raw[0]), int(raw[1]), int(raw[2])


@lru_cache(maxsize=1)
def _raw_map() -> dict[str, dict[str, Any]]:
    path = config.DATA_DIR / "characters.json"
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    return {str(k): dict(v) for k, v in (data.get("characters") or {}).items()}


def _resolve(character_id: str) -> dict[str, Any]:
    raw = _raw_map()
    node = raw.get(character_id)
    if node is None:
        raise KeyError(f"Unknown character: {character_id}")
    alias = node.get("alias")
    if alias:
        return _resolve(str(alias))
    return node


@lru_cache(maxsize=64)
def get_character(character_id: str) -> CharacterDef:
    cid = character_id.strip()
    node = _resolve(cid)
    app_raw = node.get("appearance") or {}
    appearance = AppearanceDef(
        skin=_color(app_raw.get("skin"), (210, 170, 140)),
        hair=_color(app_raw.get("hair"), (50, 40, 35)),
        outfit=_color(app_raw.get("outfit"), (80, 90, 110)),
        features=tuple(str(f) for f in (app_raw.get("features") or [])),
    )
    ab = node.get("abilities") or {}
    color = appearance.outfit
    return CharacterDef(
        id=cid,
        name=str(node.get("name", cid)),
        race_id=str(node.get("race_id", "human")),
        class_id=str(node.get("class_id", "commoner")),
        role=str(node.get("role", "npc")),
        level=int(node.get("level", 1)),
        max_hp=int(node.get("max_hp", 10)),
        hp=int(node.get("hp", node.get("max_hp", 10))),
        armor_class=int(node.get("armor_class", 10)),
        attack_ability=str(node.get("attack_ability", "str")),
        abilities={k: int(ab.get(k, 10)) for k in ("str", "dex", "con", "int", "wis", "cha")},
        equipped_weapon_id=str(node.get("equipped_weapon_id", "")),
        combat_actions=tuple(str(a) for a in (node.get("combat_actions") or [])),
        appearance=appearance,
        blurb=str(node.get("blurb", "")),
        color=color,
    )


def character_ids() -> list[str]:
    return sorted(k for k, v in _raw_map().items() if "alias" not in v)


def try_get_character(character_id: str) -> CharacterDef | None:
    try:
        return get_character(character_id)
    except KeyError:
        return None


def sheet_from_character(character_id: str) -> CharacterSheet:
    """Build CharacterSheet for companions / combat from cast entry."""
    c = get_character(character_id)
    ab = c.abilities or {}
    return CharacterSheet(
        name=c.name,
        level=c.level,
        race_id=c.race_id,
        class_id=c.class_id,
        race_name=_race_name(c.race_id),
        class_name=_class_name(c.class_id),
        abilities=AbilityScores(
            **{k: int(ab.get(k, 10)) for k in ("str", "dex", "con", "int", "wis", "cha")}
        ),
        max_hp=c.max_hp,
        hp=c.hp,
        armor_class=c.armor_class,
        attack_ability=c.attack_ability,
        color=c.color,
        equipped_weapon_id=c.equipped_weapon_id,
        companion_id=character_id if c.role == "companion" else "",
        combat_action_ids=list(c.combat_actions),
    )


def _race_name(race_id: str) -> str:
    try:
        from game.characters.catalog import get_race

        return get_race(race_id).name
    except KeyError:
        return race_id


def _class_name(class_id: str) -> str:
    try:
        from game.characters.catalog import get_class

        return get_class(class_id).name
    except KeyError:
        return class_id


def resolve_visual_id(*, entity_name: str = "", visual_id: str = "", template_id: str = "") -> str:
    """Pick best characters.json key for a combatant / map object."""
    for key in (visual_id, template_id):
        if key and try_get_character(key):
            return key
    name = (entity_name or "").strip()
    if not name:
        return ""
    # Exact then prefix match against cast names / ids
    for cid in character_ids():
        c = get_character(cid)
        if c.name == name or name.startswith(c.name):
            return cid
    lowered = name.lower()
    for cid in character_ids():
        if cid in lowered or get_character(cid).name.lower() in lowered:
            return cid
    return ""
