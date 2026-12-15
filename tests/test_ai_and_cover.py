"""Half cover (+2 AC) and tactical combat AI."""

from __future__ import annotations

from combat_engine.ai import pick_targets, take_turn
from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid, cells_on_line
from combat_engine.models import (
    Ability,
    Action,
    ActionType,
    Condition,
    DamageType,
    Entity,
    Stats,
)


def _melee(**kwargs) -> Action:
    return Action(
        name=kwargs.get("name", "Удар"),
        action_type=ActionType.ACTION,
        ability=Ability.STR,
        damage_formula=kwargs.get("dmg", "1d6+2"),
        damage_type=DamageType.SLASHING,
        range_cells=1,
        is_attack=True,
        attack_bonus_extra=kwargs.get("bonus_extra", 0),
    )


def _bow() -> Action:
    return Action(
        name="Лук",
        action_type=ActionType.ACTION,
        ability=Ability.DEX,
        damage_formula="1d6+2",
        damage_type=DamageType.PIERCING,
        range_cells=6,
        is_attack=True,
        tags=["ranged"],
    )


def _fireball() -> Action:
    return Action(
        name="Огненные ладони",
        action_type=ActionType.ACTION,
        ability=Ability.INT,
        damage_formula="3d6",
        damage_type=DamageType.FIRE,
        range_cells=2,
        aoe_radius=1,
        save_ability=Ability.DEX,
        half_damage_on_save=True,
        is_attack=False,
        tags=["aoe", "spell"],
    )


def _unit(
    name: str,
    team: str,
    pos: tuple[int, int],
    *,
    actions: list[Action] | None = None,
    hp: int = 20,
    traits: list[str] | None = None,
) -> Entity:
    return Entity(
        name=name,
        team=team,
        max_hp=hp,
        ac=12,
        stats=Stats(strength=14, dexterity=14, constitution=12, intelligence=12),
        speed_cells=6,
        position=pos,
        proficiency_bonus=2,
        actions=list(actions or [_melee()]),
        traits=list(traits or []),
    )


def _force_turn(engine: CombatEngine, entity: Entity) -> None:
    guard = 0
    while engine.current_actor is not entity and not engine.is_finished and guard < 24:
        engine.end_turn()
        guard += 1
    assert engine.current_actor is entity


# --- Cover ------------------------------------------------------------------


def test_bresenham_line_includes_endpoints():
    line = cells_on_line((0, 0), (3, 1))
    assert line[0] == (0, 0)
    assert line[-1] == (3, 1)
    assert len(line) >= 3


def test_cover_bonus_obstacle_on_line():
    grid = BattleGrid(8, 8, obstacles={(3, 2)})
    # Attacker (1,2) → target (5,2); cell (3,2) is wall on the line
    assert grid.get_cover_bonus((1, 2), (5, 2)) == 2


def test_cover_bonus_zero_in_melee_and_clear_shot():
    grid = BattleGrid(8, 8, obstacles={(3, 2)})
    assert grid.get_cover_bonus((2, 2), (3, 3)) == 0  # melee adjacent
    assert grid.get_cover_bonus((1, 1), (1, 5)) == 0  # clear vertical


def test_ranged_attack_uses_cover_ac():
    grid = BattleGrid(10, 10, obstacles={(4, 3)})
    shooter = _unit("Лучник", "players", (1, 3), actions=[_bow()])
    target = _unit("Мишень", "enemies", (7, 3), hp=40)
    engine = CombatEngine([shooter, target], grid=grid, rng_seed=1)
    engine.start()
    _force_turn(engine, shooter)
    assert grid.get_cover_bonus(shooter.position, target.position) == 2
    engine.execute_action(shooter, shooter.actions[0], target=target)
    rolls = engine.event_bus.of_type("AttackRolled")
    assert rolls
    assert rolls[-1].payload["cover_bonus"] == 2
    assert rolls[-1].payload["ac"] == target.ac + 2
    assert "укрытие +2 AC" in rolls[-1].message


# --- AI ---------------------------------------------------------------------


def test_ai_ignores_unconscious_while_active_remain():
    grid = BattleGrid(8, 8)
    foe = _unit("Враг", "enemies", (4, 4), actions=[_melee()])
    down = _unit("Лежит", "players", (3, 4), hp=1)
    down.hp = 0
    down.uses_death_saves = True
    down.add_condition(Condition.UNCONSCIOUS, -1)
    alive = _unit("Стоит", "players", (5, 4), hp=8)
    engine = CombatEngine([foe, down, alive], grid=grid, rng_seed=2)
    engine.start()
    picks = pick_targets(engine, foe)
    assert picks
    assert all(p.id != down.id for p in picks)
    assert picks[0].id == alive.id


def test_ai_archer_disengages_from_melee():
    grid = BattleGrid(10, 10)
    archer = _unit("Лучник", "enemies", (3, 3), actions=[_bow()], hp=30)
    hero = _unit("Герой", "players", (4, 3), actions=[_melee()], hp=40)
    engine = CombatEngine([archer, hero], grid=grid, rng_seed=5)
    engine.start()
    _force_turn(engine, archer)
    assert hero.reaction_available
    assert grid.get_distance(archer.position, hero.position) == 1
    take_turn(engine, archer)
    # Disengage used and/or left the threatened square
    assert archer.is_disengaged or grid.get_distance(archer.position, hero.position) > 1
    tactics = engine.event_bus.of_type("TacticalActionUsed")
    assert any(e.payload.get("tag") == "disengage" for e in tactics)
    # Should not have provoked OA (disengage before leaving)
    assert engine.event_bus.of_type("OpportunityAttackTriggered") == []


def test_ai_aoe_skips_allies():
    grid = BattleGrid(10, 10)
    mage = _unit("Маг", "enemies", (2, 2), actions=[_fireball(), _melee()], hp=30)
    ally = _unit("Союзник", "enemies", (4, 3), actions=[_melee()], hp=20)
    hero = _unit("Герой", "players", (4, 4), actions=[_melee()], hp=40)
    engine = CombatEngine([mage, ally, hero], grid=grid, rng_seed=3)
    engine.start()
    _force_turn(engine, mage)
    take_turn(engine, mage)
    aoe = engine.event_bus.of_type("AoeResolved")
    # If AOE fired, ally must not be among targets
    for ev in aoe:
        assert ally.id not in ev.payload.get("target_ids", [])
    # Ally should still be alive and unharmed by friendly fire
    assert ally.is_alive
    dmg_to_ally = [
        e
        for e in engine.event_bus.of_type("DamageDealt")
        if e.payload.get("target_id") == ally.id
    ]
    assert dmg_to_ally == []
