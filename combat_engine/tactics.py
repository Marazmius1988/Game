"""Standard D&D 5e tactical actions (Dash / Disengage / Dodge) for combat_engine."""

from __future__ import annotations

from combat_engine.models import Ability, Action, ActionType, Condition, DamageType, Entity


def make_dash() -> Action:
    return Action(
        name="Рывок",
        action_type=ActionType.ACTION,
        ability=Ability.DEX,
        damage_formula="0",
        damage_type=DamageType.NONE,
        is_attack=False,
        range_cells=0,
        tags=["dash"],
        description="Удвоить оставшееся движение (speed_cells).",
    )


def make_disengage(*, bonus: bool = False) -> Action:
    return Action(
        name="Отход",
        action_type=ActionType.BONUS_ACTION if bonus else ActionType.ACTION,
        ability=Ability.DEX,
        damage_formula="0",
        damage_type=DamageType.NONE,
        is_attack=False,
        range_cells=0,
        tags=["disengage"],
        description=(
            "Безопасный отход: без атак по возможности до вашего следующего хода."
            + (" (Хитрость плута — бонусное действие)" if bonus else "")
        ),
    )


def make_dodge() -> Action:
    return Action(
        name="Уклонение",
        action_type=ActionType.ACTION,
        ability=Ability.DEX,
        damage_formula="0",
        damage_type=DamageType.NONE,
        is_attack=False,
        range_cells=0,
        apply_condition=Condition.DODGING,
        condition_duration_turns=-1,
        tags=["dodge"],
        description="Атаки по вам — с помехой до вашего следующего хода.",
    )


def has_cunning_action(entity: Entity) -> bool:
    return entity.has_trait("cunning_action") or entity.has_trait("sneak_attack")


def ensure_tactical_actions(entity: Entity) -> None:
    """
    Attach Dash / Disengage / Dodge if missing.

    Rogues (sneak_attack / cunning_action) get Disengage as a bonus action.
    """
    by_tag: dict[str, Action] = {}
    for action in entity.actions:
        for tag in ("dash", "disengage", "dodge"):
            if action.has_tag(tag) and tag not in by_tag:
                by_tag[tag] = action

    if "dash" not in by_tag:
        entity.actions.append(make_dash())

    cunning = has_cunning_action(entity)
    if "disengage" in by_tag:
        existing = by_tag["disengage"]
        want = ActionType.BONUS_ACTION if cunning else ActionType.ACTION
        if existing.action_type is not want:
            existing.action_type = want
    else:
        entity.actions.append(make_disengage(bonus=cunning))

    if "dodge" not in by_tag:
        entity.actions.append(make_dodge())


def basic_melee_action(attacker: Entity) -> Action:
    """Prefer the attacker's first melee attack; else a bare-bones strike."""
    for action in attacker.actions:
        if (
            action.is_attack
            and action.range_cells <= 1
            and not action.is_aoe
            and action.damage_type is not DamageType.NONE
        ):
            return action
    return Action(
        name="Удар",
        action_type=ActionType.ACTION,
        ability=Ability.STR,
        damage_formula="1d4",
        damage_type=DamageType.BLUDGEONING,
        range_cells=1,
        is_attack=True,
        description="Атака по возможности",
    )
