"""Tests for tactical BattleGrid and grid-aware CombatEngine."""

from __future__ import annotations

import pytest

from combat_engine.engine import CombatEngine, MovementError, OutOfRangeError
from combat_engine.grid import BattleGrid, chebyshev
from combat_engine.models import Ability, Action, ActionType, DamageType, Entity, Stats


def _pawn(name: str, team: str, pos: tuple[int, int], *, hp: int = 10) -> Entity:
    return Entity(
        name=name,
        team=team,
        max_hp=hp,
        ac=12,
        stats=Stats(strength=14, dexterity=12),
        speed_cells=6,
        position=pos,
        proficiency_bonus=2,
        actions=[
            Action(
                name="Удар",
                action_type=ActionType.ACTION,
                ability=Ability.STR,
                damage_formula="1d6+2",
                damage_type=DamageType.SLASHING,
                range_cells=1,
            )
        ],
    )


def test_chebyshev_distance():
    assert chebyshev((0, 0), (0, 0)) == 0
    assert chebyshev((0, 0), (3, 0)) == 3
    assert chebyshev((0, 0), (0, 4)) == 4
    assert chebyshev((0, 0), (3, 4)) == 4  # diagonal counts as max
    assert BattleGrid(5, 5).get_distance((1, 1), (3, 2)) == 2


def test_find_path_around_obstacles():
    grid = BattleGrid(5, 5, obstacles={(2, 1), (2, 2), (2, 3)})
    path = grid.find_path((0, 2), (4, 2))
    assert path[0] == (0, 2)
    assert path[-1] == (4, 2)
    assert all(p not in grid.obstacles for p in path)
    assert BattleGrid.path_cost(path) >= 4


def test_find_path_blocked_returns_empty():
    grid = BattleGrid(3, 3, obstacles={(1, 0), (1, 1), (1, 2)})
    assert grid.find_path((0, 1), (2, 1)) == []


def test_walkable_and_bounds():
    grid = BattleGrid(3, 3, obstacles={(1, 1)})
    assert grid.is_in_bounds((0, 0))
    assert not grid.is_in_bounds((3, 0))
    assert grid.is_walkable((0, 0))
    assert not grid.is_walkable((1, 1))
    grid.place("a", (0, 0))
    assert not grid.is_walkable((0, 0))
    assert grid.is_walkable((0, 0), ignore_id="a")


def test_move_entity_spends_movement_and_updates_position():
    a = _pawn("A", "t1", (0, 0))
    b = _pawn("B", "t2", (5, 0))
    grid = BattleGrid(8, 8)
    engine = CombatEngine([a, b], grid=grid, rng_seed=1)
    engine.start()
    engine.initiative_order = [a, b]
    engine.turn_index = 0
    a.resources.reset(6)
    path = engine.move_entity(a, (3, 0))
    assert a.position == (3, 0)
    assert BattleGrid.path_cost(path) == 3
    assert a.resources.movement == 3
    assert grid.position_of(a.id) == (3, 0)
    moved = [e for e in engine.event_log if e.type == "EntityMoved"]
    assert moved
    assert moved[-1].payload["movement_spent"] == 3


def test_move_out_of_bounds_and_occupied_forbidden():
    a = _pawn("A", "t1", (1, 1))
    b = _pawn("B", "t2", (2, 1))
    grid = BattleGrid(4, 4)
    engine = CombatEngine([a, b], grid=grid, rng_seed=0)
    engine.start()
    engine.initiative_order = [a, b]
    engine.turn_index = 0
    a.resources.reset(6)
    with pytest.raises(MovementError):
        engine.move_entity(a, (9, 9))
    with pytest.raises(MovementError):
        engine.move_entity(a, b.position)


def test_move_insufficient_movement():
    a = _pawn("A", "t1", (0, 0))
    b = _pawn("B", "t2", (7, 7))
    grid = BattleGrid(8, 8)
    engine = CombatEngine([a, b], grid=grid, rng_seed=0)
    engine.start()
    engine.initiative_order = [a, b]
    engine.turn_index = 0
    a.resources.movement = 2
    with pytest.raises(MovementError, match="Не хватает движения"):
        engine.move_entity(a, (5, 0))


def test_attack_out_of_range_raises():
    a = _pawn("A", "t1", (0, 0))
    b = _pawn("B", "t2", (5, 0))
    grid = BattleGrid(8, 8)
    engine = CombatEngine([a, b], grid=grid, rng_seed=0)
    engine.start()
    engine.initiative_order = [a, b]
    engine.turn_index = 0
    a.resources.reset(6)
    with pytest.raises(OutOfRangeError):
        engine.execute_action(a, a.actions[0], b)
    # Action resource must NOT be spent when range check fails
    assert a.resources.action is True


def test_attack_in_range_after_move():
    a = _pawn("A", "t1", (0, 0), hp=20)
    b = _pawn("B", "t2", (2, 0), hp=5)
    b.ac = 5
    grid = BattleGrid(8, 8)
    engine = CombatEngine([a, b], grid=grid, rng_seed=2)
    engine.start()
    engine.initiative_order = [a, b]
    engine.turn_index = 0
    a.resources.reset(6)
    engine.move_entity(a, (1, 0))
    assert grid.get_distance(a.position, b.position) == 1
    ok = engine.execute_action(a, a.actions[0], b)
    assert ok is True


def test_speed_cells_from_feet():
    e = Entity(
        name="X",
        team="t",
        max_hp=5,
        ac=10,
        speed_feet=30,
        actions=[],
    )
    assert e.speed_cells == 6
    assert e.speed == 6


def test_legacy_combat_without_grid_still_works():
    a = _pawn("A", "good", (0, 0))
    b = _pawn("B", "bad", (0, 0))
    engine = CombatEngine([a, b], rng_seed=3)
    result = engine.run_to_completion()
    assert result.winning_team in {"good", "bad", None}
    assert engine.grid is None
