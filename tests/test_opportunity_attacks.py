"""Opportunity attacks + Dash / Disengage / Dodge."""

from __future__ import annotations

from combat_engine.dice import RollMode
from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid
from combat_engine.models import (
    Ability,
    Action,
    ActionType,
    Condition,
    DamageType,
    Entity,
    Stats,
)
from combat_engine.tactics import ensure_tactical_actions


def _melee(name: str = "Удар") -> Action:
    return Action(
        name=name,
        action_type=ActionType.ACTION,
        ability=Ability.STR,
        damage_formula="1d8+2",
        damage_type=DamageType.SLASHING,
        range_cells=1,
        is_attack=True,
    )


def _fighter(
    name: str,
    team: str,
    pos: tuple[int, int],
    *,
    hp: int = 30,
    traits: list[str] | None = None,
) -> Entity:
    return Entity(
        name=name,
        team=team,
        max_hp=hp,
        ac=12,
        stats=Stats(strength=16, dexterity=12, constitution=14),
        speed_cells=6,
        position=pos,
        proficiency_bonus=2,
        actions=[_melee()],
        traits=list(traits or []),
    )


def _start(hero: Entity, foe: Entity, *, seed: int = 1) -> CombatEngine:
    grid = BattleGrid(8, 8)
    engine = CombatEngine([hero, foe], grid=grid, rng_seed=seed)
    engine.start()
    return engine


def _force_turn(engine: CombatEngine, entity: Entity) -> None:
    """Rotate initiative until ``entity`` is the current actor."""
    guard = 0
    while engine.current_actor is not entity and not engine.is_finished and guard < 20:
        engine.end_turn()
        guard += 1
    assert engine.current_actor is entity


# --- Opportunity attacks -----------------------------------------------------


def test_opportunity_attack_on_leave_and_one_reaction():
    hero = _fighter("Герой", "players", (2, 2), hp=40)
    foe = _fighter("Враг", "enemies", (3, 2), hp=40)
    engine = _start(hero, foe, seed=7)
    _force_turn(engine, hero)

    assert foe.reaction_available
    # Leave the square adjacent to foe → OA
    path = engine.move_entity(hero, (1, 2))
    assert path[0] == (2, 2)
    oas = engine.event_bus.of_type("OpportunityAttackTriggered")
    assert len(oas) == 1
    assert oas[0].payload["attacker_id"] == foe.id
    assert oas[0].payload["target_id"] == hero.id
    assert not foe.reaction_available

    # Same foe cannot OA again this round
    if hero.is_active_in_combat and hero.resources.movement > 0:
        # Step back next to foe then leave again
        engine.move_entity(hero, (2, 2))
        before = len(engine.event_bus.of_type("OpportunityAttackTriggered"))
        if hero.resources.movement > 0 and hero.is_active_in_combat:
            engine.move_entity(hero, (1, 2))
        after = len(engine.event_bus.of_type("OpportunityAttackTriggered"))
        assert after == before

    # Reaction restores on foe's next turn
    _force_turn(engine, foe)
    assert foe.reaction_available


def test_oa_interrupted_when_target_drops():
    hero = _fighter("Герой", "players", (2, 2), hp=1)
    foe = _fighter("Враг", "enemies", (3, 2), hp=40)
    # Guaranteed hit/damage: high attack, flat damage
    foe.actions = [
        Action(
            name="Добивание",
            action_type=ActionType.ACTION,
            ability=Ability.STR,
            attack_bonus_extra=20,
            damage_formula="1d1+20",
            damage_type=DamageType.SLASHING,
            range_cells=1,
            is_attack=True,
        )
    ]
    engine = _start(hero, foe, seed=3)
    _force_turn(engine, hero)
    path = engine.move_entity(hero, (0, 2))
    assert engine.event_bus.of_type("OpportunityAttackTriggered")
    # Movement interrupted — never reaches far cell
    assert hero.position != (0, 2)
    assert path[-1] == hero.position
    assert not hero.is_active_in_combat


def test_disengage_blocks_opportunity_attack():
    hero = _fighter("Герой", "players", (2, 2))
    foe = _fighter("Враг", "enemies", (3, 2))
    engine = _start(hero, foe, seed=2)
    _force_turn(engine, hero)
    dash = next(a for a in hero.actions if a.has_tag("disengage"))
    assert dash.action_type is ActionType.ACTION
    assert engine.execute_action(hero, dash)
    assert hero.is_disengaged
    engine.move_entity(hero, (0, 2))
    assert engine.event_bus.of_type("OpportunityAttackTriggered") == []
    assert foe.reaction_available


def test_rogue_cunning_disengage_is_bonus_action():
    rogue = _fighter("Плут", "players", (2, 2), traits=["sneak_attack", "cunning_action"])
    foe = _fighter("Враг", "enemies", (3, 2))
    ensure_tactical_actions(rogue)
    dis = next(a for a in rogue.actions if a.has_tag("disengage"))
    assert dis.action_type is ActionType.BONUS_ACTION

    engine = _start(rogue, foe, seed=4)
    _force_turn(engine, rogue)
    dis = next(a for a in rogue.actions if a.has_tag("disengage"))
    assert engine.execute_action(rogue, dis)
    assert rogue.is_disengaged
    assert rogue.resources.action  # action still free
    assert not rogue.resources.bonus_action
    engine.move_entity(rogue, (0, 2))
    assert engine.event_bus.of_type("OpportunityAttackTriggered") == []


def test_dash_adds_speed_to_movement():
    hero = _fighter("Герой", "players", (1, 1))
    foe = _fighter("Враг", "enemies", (6, 6))
    engine = _start(hero, foe, seed=5)
    _force_turn(engine, hero)
    before = hero.resources.movement
    assert before == hero.speed
    dash = next(a for a in hero.actions if a.has_tag("dash"))
    assert engine.execute_action(hero, dash)
    assert hero.resources.movement == before + hero.speed
    assert not hero.resources.action
    events = engine.event_bus.of_type("TacticalActionUsed")
    assert any(e.payload.get("tag") == "dash" for e in events)


def test_dodge_imposes_disadvantage():
    hero = _fighter("Герой", "players", (2, 2))
    foe = _fighter("Враг", "enemies", (3, 2))
    engine = _start(hero, foe, seed=9)
    _force_turn(engine, hero)
    dodge = next(a for a in hero.actions if a.has_tag("dodge"))
    assert engine.execute_action(hero, dodge)
    assert hero.has_condition(Condition.DODGING)

    _force_turn(engine, foe)
    # Attack hero while dodging — mode must be disadvantage (no other adv/dis)
    atk = foe.actions[0]
    engine.execute_action(foe, atk, target=hero)
    rolls = engine.event_bus.of_type("AttackRolled")
    assert rolls
    assert rolls[-1].payload["mode"] == RollMode.DISADVANTAGE.value

    # Dodge clears at start of hero's next turn
    _force_turn(engine, hero)
    assert not hero.has_condition(Condition.DODGING)


def test_disengage_clears_on_own_next_turn():
    hero = _fighter("Герой", "players", (2, 2))
    foe = _fighter("Враг", "enemies", (5, 5))
    engine = _start(hero, foe, seed=8)
    _force_turn(engine, hero)
    dis = next(a for a in hero.actions if a.has_tag("disengage"))
    assert engine.execute_action(hero, dis)
    assert hero.is_disengaged
    _force_turn(engine, foe)
    assert hero.is_disengaged  # still until hero's turn
    _force_turn(engine, hero)
    assert not hero.is_disengaged
