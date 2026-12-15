"""
Read-only hit / save chance estimates for combat UI (no pygame).

Mirrors ``CombatEngine._resolve_attack`` rules: nat 1 miss, nat 20 hit,
advantage/disadvantage cancellation, ranged cover bonus.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from combat_engine.dice import RollMode
from combat_engine.models import Action, Condition, DamageType, Entity

if TYPE_CHECKING:
    from combat_engine.grid import BattleGrid


@dataclass(frozen=True)
class HitEstimate:
    """Preview of an action against a target (or self)."""

    kind: str
    """``attack`` | ``save`` | ``heal`` | ``tactical`` | ``other``."""
    label: str
    """Short HUD string, e.g. ``65%`` or ``SAVE DC 13 (DEX)``."""
    chance: float | None = None
    """0..1 hit chance or save-fail chance when applicable."""
    mode: str = "normal"
    cover_bonus: int = 0
    detail: str = ""


def _face_hits(*, face: int, bonus: int, ac: int) -> bool:
    if face == 1:
        return False
    if face == 20:
        return True
    return face + bonus >= ac


def hit_chance_normal(*, bonus: int, ac: int) -> float:
    hits = sum(1 for f in range(1, 21) if _face_hits(face=f, bonus=bonus, ac=ac))
    return hits / 20.0


def hit_chance_advantage(*, bonus: int, ac: int) -> float:
    hits = 0
    for a in range(1, 21):
        for b in range(1, 21):
            if _face_hits(face=max(a, b), bonus=bonus, ac=ac):
                hits += 1
    return hits / 400.0


def hit_chance_disadvantage(*, bonus: int, ac: int) -> float:
    hits = 0
    for a in range(1, 21):
        for b in range(1, 21):
            if _face_hits(face=min(a, b), bonus=bonus, ac=ac):
                hits += 1
    return hits / 400.0


def hit_chance_for_mode(*, bonus: int, ac: int, mode: RollMode) -> float:
    if mode is RollMode.ADVANTAGE:
        return hit_chance_advantage(bonus=bonus, ac=ac)
    if mode is RollMode.DISADVANTAGE:
        return hit_chance_disadvantage(bonus=bonus, ac=ac)
    return hit_chance_normal(bonus=bonus, ac=ac)


def save_fail_chance(*, modifier: int, dc: int) -> float:
    """Approximate chance the target fails ``d20 + mod >= DC`` (no auto 1/20)."""
    fails = sum(1 for f in range(1, 21) if f + modifier < dc)
    return fails / 20.0


def attack_roll_context(
    actor: Entity,
    action: Action,
    target: Entity,
    *,
    grid: "BattleGrid | None" = None,
) -> tuple[RollMode, int, int]:
    """
    Return ``(mode, attack_bonus, effective_ac)`` matching engine resolution.
    """
    adv, dis = actor.attack_roll_mode_counts()
    if target.has_condition(Condition.PRONE) or target.has_condition(Condition.UNCONSCIOUS):
        adv += 1
    if target.has_condition(Condition.DODGING):
        dis += 1
    mode = _resolve_mode(adv, dis)
    bonus = action.attack_bonus(actor)
    cover = 0
    if grid is not None and action.range_cells > 1:
        cover = grid.get_cover_bonus(actor.position, target.position)
    return mode, bonus, target.ac + cover


def _resolve_mode(advantages: int, disadvantages: int) -> RollMode:
    has_adv = advantages > 0
    has_dis = disadvantages > 0
    if has_adv and has_dis:
        return RollMode.NORMAL
    if has_adv:
        return RollMode.ADVANTAGE
    if has_dis:
        return RollMode.DISADVANTAGE
    return RollMode.NORMAL


def estimate_hit_chance(
    actor: Entity,
    action: Action,
    target: Entity | None = None,
    *,
    grid: "BattleGrid | None" = None,
) -> HitEstimate:
    """
    Estimate outcome preview for the selected action.

    For attacks: probability of hitting ``target``.
    For save-based AOE/spells: DC + fail chance if ``target`` given.
    For heals: formula label.
    """
    if action.has_tag("dash") or action.has_tag("disengage") or action.has_tag("dodge"):
        return HitEstimate(kind="tactical", label=action.name, detail=action.description)

    is_heal = (not action.is_attack) and action.damage_type is DamageType.NONE and not action.is_aoe
    if is_heal or action.has_tag("second_wind") or action.has_tag("heal"):
        return HitEstimate(
            kind="heal",
            label=f"HEAL {action.damage_formula}",
            detail=action.name,
        )

    if action.is_aoe and action.save_ability is not None:
        dc = action.resolve_save_dc(actor)
        abil = action.save_ability.value.upper()
        fail = None
        extra = ""
        if target is not None and target.is_alive:
            mod = target.stats.mod_for(action.save_ability)
            fail = save_fail_chance(modifier=mod, dc=dc)
            extra = f" · провал ~{int(round(fail * 100))}%"
        return HitEstimate(
            kind="save",
            label=f"SAVE DC {dc} ({abil}){extra}",
            chance=fail,
            detail=action.name,
        )

    if action.is_attack:
        if target is None or not target.is_alive:
            return HitEstimate(kind="attack", label="—", detail="нет цели")
        mode, bonus, eff_ac = attack_roll_context(actor, action, target, grid=grid)
        chance = hit_chance_for_mode(bonus=bonus, ac=eff_ac, mode=mode)
        pct = int(round(chance * 100))
        # Clamp display away from claiming 0%/100% when extremes exist
        tags: list[str] = []
        cover = 0
        if grid is not None and action.range_cells > 1:
            cover = grid.get_cover_bonus(actor.position, target.position)
            if cover:
                tags.append("Укрытие")
        if mode is RollMode.ADVANTAGE:
            tags.append("ADV")
        elif mode is RollMode.DISADVANTAGE:
            tags.append("DIS")
        suffix = f" ({', '.join(tags)})" if tags else ""
        return HitEstimate(
            kind="attack",
            label=f"{pct}%{suffix}",
            chance=chance,
            mode=mode.value,
            cover_bonus=cover,
            detail=f"+{bonus} vs AC {eff_ac}",
        )

    if action.save_ability is not None and target is not None:
        dc = action.resolve_save_dc(actor)
        abil = action.save_ability.value.upper()
        mod = target.stats.mod_for(action.save_ability)
        fail = save_fail_chance(modifier=mod, dc=dc)
        return HitEstimate(
            kind="save",
            label=f"SAVE DC {dc} ({abil}) · провал ~{int(round(fail * 100))}%",
            chance=fail,
            detail=action.name,
        )

    return HitEstimate(kind="other", label=action.name, detail=action.description)
