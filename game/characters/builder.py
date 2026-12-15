"""Build a CharacterSheet from race + class definitions."""

from __future__ import annotations

from game import config
from game.characters.catalog import ClassDef, RaceDef, get_class, get_race
from game.characters.stats import ABILITIES, AbilityScores, CharacterSheet


def _clamp(score: int) -> int:
    return max(config.ABILITY_MIN, min(config.ABILITY_MAX, score))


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
    scores = {ability: config.ABILITY_DEFAULT for ability in ABILITIES}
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
        equipped_weapon_id=str(klass.starting_weapon_id or "shortsword"),
    )
