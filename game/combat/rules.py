"""
Simplified combat rules (design target).

Not a full D&D 5e implementation — keep formulas here so agents change rules in one place.
"""

from __future__ import annotations

from game.core.dice import ability_modifier, d20_check, roll_expr


def attack_roll(
    attack_bonus: int,
    armor_class: int,
    rng=None,
) -> dict:
    """Melee/ranged attack: d20 + bonus vs AC. Crit on natural 20, miss on natural 1."""
    result = d20_check(modifier=attack_bonus, dc=armor_class, rng=rng)
    result["hit"] = result["success"] and not result["fumble"]
    if result["critical"]:
        result["hit"] = True
    return result


def damage_roll(dice_expr: str, ability_mod: int = 0, critical: bool = False, rng=None) -> int:
    """Roll damage; on crit roll dice twice then add modifier once (simplified)."""
    if critical:
        return roll_expr(dice_expr, rng) + roll_expr(dice_expr, rng) + ability_mod
    return roll_expr(dice_expr, rng) + ability_mod


def initiative(dexterity: int, rng=None) -> int:
    return d20_check(modifier=ability_modifier(dexterity), dc=0, rng=rng)["total"]


# Proficiency by character level (very flat curve for MVP)
def proficiency_bonus(level: int) -> int:
    return 2 + (max(1, level) - 1) // 4
