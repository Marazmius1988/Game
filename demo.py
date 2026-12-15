#!/usr/bin/env python3
"""Console demo: tactical grid combat — 2 warriors vs 2 goblins on a 10×10 map."""

from __future__ import annotations

import sys

from combat_engine import (
    Action,
    ActionType,
    CombatEngine,
    Condition,
    DamageType,
    Entity,
    Stats,
)
from combat_engine.engine import OutOfRangeError
from combat_engine.grid import BattleGrid
from combat_engine.models import Ability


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
        team="Герои",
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
        team="Гоблины",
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


def _glyphs(entities: list[Entity]) -> dict[tuple[int, int], str]:
    marks = {}
    for ent in entities:
        if not ent.is_alive:
            continue
        marks[ent.position] = ent.name[0].upper()
    return marks


def print_grid(grid: BattleGrid, entities: list[Entity]) -> None:
    print(grid.render_ascii(labels=_glyphs(entities)))
    for ent in entities:
        status = "жив" if ent.is_alive else "мертв"
        print(
            f"  {ent.name:8} {ent.position} HP {ent.hp}/{ent.max_hp} "
            f"move={ent.resources.movement} ({status})"
        )


def main() -> int:
    grid = BattleGrid(
        10,
        10,
        obstacles={(4, 4), (4, 5), (5, 4), (5, 5), (7, 2)},
    )
    fighters = [
        warrior("Алёна", (1, 1), archer=True),  # лучница
        warrior("Борис", (2, 1)),
        goblin("Грох", (8, 8)),
        goblin("Снибл", (8, 7)),
    ]
    engine = CombatEngine(fighters, grid=grid, rng_seed=42)

    print("=" * 64)
    print("  DEMO: тактическая сетка 10×10 (1 кл. = 5 фт, Чебышёв)")
    print("  Алёна с луком range=6; стены в центре")
    print("=" * 64)
    print("\nСтарт:")
    print_grid(grid, fighters)

    engine.start()
    steps = 0
    while not engine.is_finished and steps < 200:
        actor = engine.current_actor
        if actor and actor.can_act():
            print(f"\n--- Ход {actor.name} @ {actor.position} (раунд {engine.round_number}) ---")
            engine.auto_act(actor)
            # bonus if in melee range
            if actor.resources.bonus_action and not engine.is_finished:
                for action in actor.actions:
                    if (
                        action.action_type is ActionType.BONUS_ACTION
                        and actor.cooldown_ready(action)
                        and action.is_attack
                    ):
                        enemies = engine.enemies_of(actor)
                        if not enemies:
                            break
                        enemies.sort(
                            key=lambda e: grid.get_distance(actor.position, e.position)
                        )
                        if grid.get_distance(actor.position, enemies[0].position) <= action.range_cells:
                            try:
                                engine.execute_action(actor, action, enemies[0])
                            except OutOfRangeError:
                                pass
                        break
            print_grid(grid, fighters)
        engine.advance()
        steps += 1

    print()
    for event in engine.event_log:
        if event.type in {
            "RoundStarted",
            "EntityMoved",
            "AttackRolled",
            "DamageDealt",
            "EntityDied",
            "CombatEnded",
            "ActionFailed",
        }:
            if event.type == "RoundStarted":
                print(f"\n{event.message}")
            else:
                print(f"  {event.message}")

    print()
    print("-" * 64)
    result = engine.result()
    if result.winning_team:
        print(f"Победитель: {result.winning_team} за {result.rounds} раунд(ов)")
    else:
        print(f"Ничья / лимит ({result.rounds} раундов)")
    print_grid(grid, fighters)
    return 0


if __name__ == "__main__":
    sys.exit(main())
