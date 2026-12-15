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
    abilities: AbilityScores = field(default_factory=AbilityScores)
    max_hp: int = 10
    hp: int = 10
    armor_class: int = 10
    speed_tiles: float = 1.0

    def attack_bonus(self, ability: str = "str") -> int:
        from game.combat.rules import proficiency_bonus

        return self.abilities.modifier(ability) + proficiency_bonus(self.level)
