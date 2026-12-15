"""Ability scores and derived values."""

from __future__ import annotations

from dataclasses import dataclass, field

from game import config
from game.core.dice import ability_modifier


ABILITIES = ("str", "dex", "con", "int", "wis", "cha")


@dataclass
class AbilityScores:
    str: int = config.ABILITY_DEFAULT
    dex: int = config.ABILITY_DEFAULT
    con: int = config.ABILITY_DEFAULT
    int: int = config.ABILITY_DEFAULT
    wis: int = config.ABILITY_DEFAULT
    cha: int = config.ABILITY_DEFAULT

    def modifier(self, name: str) -> int:
        return ability_modifier(getattr(self, name))

    def as_dict(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in ABILITIES}


@dataclass
class CharacterSheet:
    name: str = "Hero"
    level: int = 1
    race_id: str = ""
    class_id: str = ""
    race_name: str = ""
    class_name: str = ""
    abilities: AbilityScores = field(default_factory=AbilityScores)
    max_hp: int = 10
    hp: int = 10
    armor_class: int = 10
    attack_ability: str = "str"
    hit_die: int = 8
    speed_tiles: float = 1.0
    color: tuple[int, int, int] = (90, 180, 255)
    equipped_weapon_id: str = ""
    """Item id from data/items.json used as primary weapon in combat."""
    companion_id: str = ""
    """Stable id from data/companions.json when this sheet is a recruitable ally."""
    combat_action_ids: list[str] = field(default_factory=list)
    """Optional combat_engine action ids (overrides class defaults when set)."""

    def attack_bonus(self, ability: str | None = None) -> int:
        from game.combat.rules import proficiency_bonus

        key = ability or self.attack_ability
        return self.abilities.modifier(key) + proficiency_bonus(self.level)

    def summary_line(self) -> str:
        race = self.race_name or "?"
        klass = self.class_name or "?"
        return f"{self.name} — {race} {klass} · HP {self.hp}/{self.max_hp} · AC {self.armor_class}"
