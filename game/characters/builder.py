"""Build a CharacterSheet from race + class definitions."""

from __future__ import annotations

from game import config
from game.characters.catalog import ClassDef, RaceDef, get_class, get_race
from game.characters.stats import ABILITIES, AbilityScores, CharacterSheet

# Level-1 MVP array (before racial bonuses): primary 15, CON 14, DEX 12–13, rest 10.
# Matches companion quality (Ismark STR 16) instead of flat 10s everywhere.
_SCORE_PRIMARY = 15
_SCORE_CON = 14
_SCORE_DEX = 13
_SCORE_OFF = 12
_SCORE_DUMP = 10


def _clamp(score: int) -> int:
    return max(config.ABILITY_MIN, min(config.ABILITY_MAX, score))


def _base_scores_for_class(klass: ClassDef) -> dict[str, int]:
    """Assign a readable level-1 array keyed to class role."""
    scores = {ability: _SCORE_DUMP for ability in ABILITIES}
    primary = (klass.primary_ability or klass.attack_ability or "str").lower()
    attack = (klass.attack_ability or primary).lower()
    if primary not in scores:
        primary = "str"
    if attack not in scores:
        attack = primary

    scores[primary] = _SCORE_PRIMARY
    if "con" != primary:
        scores["con"] = _SCORE_CON
    else:
        # Barbarian-like: CON is primary — keep a solid STR for weapons
        scores["str"] = max(scores["str"], _SCORE_CON)

    if "dex" != primary:
        scores["dex"] = max(scores["dex"], _SCORE_DEX if klass.ac_ability == "dex" else _SCORE_OFF)

    # Weapon ability if different from primary (e.g. cleric WIS primary, mace STR)
    if attack != primary:
        scores[attack] = max(scores[attack], _SCORE_OFF)

    # Casters still swing a STR mace / backup blade at a usable bonus
    if primary in {"int", "wis", "cha"}:
        scores["str"] = max(scores["str"], 14)

    return scores


def build_character(
    race_id: str,
    class_id: str,
    name: str = "Hero",
    level: int = 1,
) -> CharacterSheet:
    race = get_race(race_id)
    klass = get_class(class_id)
    return build_from_defs(race, klass, name=name, level=level)


def build_from_defs(
    race: RaceDef,
    klass: ClassDef,
    name: str = "Hero",
    level: int = 1,
) -> CharacterSheet:
    scores = _base_scores_for_class(klass)
    for ability, bonus in race.ability_bonuses.items():
        if ability in scores:
            scores[ability] = _clamp(scores[ability] + bonus)

    abilities = AbilityScores(**scores)
    con_mod = abilities.modifier("con")
    # Level 1: max hit die + CON mod (simplified D&D)
    max_hp = max(1, klass.hit_die + con_mod)

    if klass.ac_ability:
        armor_class = klass.base_ac + abilities.modifier(klass.ac_ability)
    else:
        armor_class = klass.base_ac

    weapon = str(klass.starting_weapon_id or "").strip()

    return CharacterSheet(
        name=name,
        level=level,
        race_id=race.id,
        class_id=klass.id,
        race_name=race.name,
        class_name=klass.name,
        abilities=abilities,
        max_hp=max_hp,
        hp=max_hp,
        armor_class=armor_class,
        attack_ability=klass.attack_ability,
        hit_die=klass.hit_die,
        color=race.color,
        equipped_weapon_id=weapon,
    )
