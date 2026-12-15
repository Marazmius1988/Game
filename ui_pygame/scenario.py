"""Shared 10×10 encounter used by play_pygame (mirrors demo.py)."""

from __future__ import annotations

from combat_engine import (
    Action,
    ActionType,
    CombatEngine,
    Condition,
    DamageType,
    Entity,
    Stats,
)
from combat_engine.grid import BattleGrid
from combat_engine.models import Ability

# Kept for demo.py / legacy imports; pygame UI uses combat_engine.loader teams.
PLAYER_TEAM = "Герои"
ENEMY_TEAM = "Гоблины"


def warrior(name: str, pos: tuple[int, int], *, archer: bool = False) -> Entity:
    actions = [
        Action(
            name="Длинный меч",
            action_type=ActionType.ACTION,
            ability=Ability.STR,
            damage_formula="1d8+3",
            damage_type=DamageType.SLASHING,
            range_cells=1,
        ),
        Action(
            name="Удар щитом",
            action_type=ActionType.BONUS_ACTION,
            ability=Ability.STR,
            damage_formula="1d4+3",
            damage_type=DamageType.BLUDGEONING,
            cooldown_turns=1,
            apply_condition=Condition.PRONE,
            condition_duration_turns=1,
            range_cells=1,
        ),
    ]
    if archer:
        actions.insert(
            0,
            Action(
                name="Короткий лук",
                action_type=ActionType.ACTION,
                ability=Ability.DEX,
                damage_formula="1d6+1",
                damage_type=DamageType.PIERCING,
                range_cells=6,
                description="Дальнобойная атака (6 клеток)",
            ),
        )
    return Entity(
        name=name,
        team=PLAYER_TEAM,
        max_hp=20,
        ac=16,
        stats=Stats(strength=16, dexterity=14, constitution=14, intelligence=10, wisdom=11, charisma=10),
        speed_cells=6,
        position=pos,
        proficiency_bonus=2,
        actions=actions,
    )


def goblin(name: str, pos: tuple[int, int]) -> Entity:
    return Entity(
        name=name,
        team=ENEMY_TEAM,
        max_hp=7,
        ac=15,
        stats=Stats(strength=8, dexterity=14, constitution=10, intelligence=10, wisdom=8, charisma=8),
        speed_cells=6,
        position=pos,
        proficiency_bonus=2,
        actions=[
            Action(
                name="Скимитар",
                action_type=ActionType.ACTION,
                ability=Ability.DEX,
                damage_formula="1d6+2",
                damage_type=DamageType.SLASHING,
                range_cells=1,
            ),
            Action(
                name="Грязный клинок",
                action_type=ActionType.ACTION,
                ability=Ability.DEX,
                damage_formula="1d4+2",
                damage_type=DamageType.POISON,
                cooldown_turns=2,
                apply_condition=Condition.POISONED,
                condition_duration_turns=2,
                range_cells=1,
            ),
        ],
    )


def build_encounter(*, rng_seed: int = 42) -> tuple[CombatEngine, BattleGrid, list[Entity]]:
    grid = BattleGrid(
        10,
        10,
        obstacles={(4, 4), (4, 5), (5, 4), (5, 5), (7, 2)},
    )
    entities = [
        warrior("Алёна", (1, 1), archer=True),
        warrior("Борис", (2, 1)),
        goblin("Грох", (8, 8)),
        goblin("Снибл", (8, 7)),
    ]
    engine = CombatEngine(entities, grid=grid, rng_seed=rng_seed)
    return engine, grid, entities
