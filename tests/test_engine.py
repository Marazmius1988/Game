"""Unit tests for headless combat_engine (D&D 5e SRD MVP)."""

from __future__ import annotations

import random

import pytest

from combat_engine.dice import DiceRoller, RollMode
from combat_engine.engine import CombatEngine
from combat_engine.models import (
    Ability,
    Action,
    ActionType,
    Condition,
    DamageType,
    Entity,
    Stats,
)


def test_ability_modifiers():
    assert Stats.modifier(1) == -5
    assert Stats.modifier(8) == -1
    assert Stats.modifier(10) == 0
    assert Stats.modifier(11) == 0
    assert Stats.modifier(12) == 1
    assert Stats.modifier(18) == 4
    assert Stats.modifier(20) == 5
    s = Stats(strength=16, dexterity=14, constitution=8)
    assert s.str_mod == 3
    assert s.dex_mod == 2
    assert s.con_mod == -1
    assert s.mod_for(Ability.STR) == 3


def test_dice_parse_and_roll():
    rng = random.Random(0)
    roller = DiceRoller(rng)
    parsed = roller.parse("2d6+3")
    assert parsed.count == 2 and parsed.sides == 6 and parsed.modifier == 3
    result = roller.roll("1d8")
    assert 1 <= result.total <= 8
    assert result.modifier == 0


def test_advantage_disadvantage_and_cancel():
    roller = DiceRoller(random.Random(1))
    assert roller.resolve_mode(1, 0) is RollMode.ADVANTAGE
    assert roller.resolve_mode(0, 1) is RollMode.DISADVANTAGE
    assert roller.resolve_mode(1, 1) is RollMode.NORMAL
    assert roller.resolve_mode(2, 1) is RollMode.NORMAL

    # Force known faces via a controllable rng sequence
    class Seq:
        def __init__(self, values):
            self.values = list(values)
            self.i = 0

        def randint(self, a, b):
            v = self.values[self.i]
            self.i += 1
            return v

    adv_roller = DiceRoller(Seq([3, 18]))  # type: ignore[arg-type]
    adv = adv_roller.roll_d20(0, mode=RollMode.ADVANTAGE)
    assert adv.d20_raw == 18
    assert adv.all_d20 == (3, 18)

    dis_roller = DiceRoller(Seq([3, 18]))  # type: ignore[arg-type]
    dis = dis_roller.roll_d20(0, mode=RollMode.DISADVANTAGE)
    assert dis.d20_raw == 3


def test_critical_damage_doubles_dice_not_modifier():
    class Seq:
        def __init__(self, values):
            self.values = list(values)
            self.i = 0

        def randint(self, a, b):
            v = self.values[self.i]
            self.i += 1
            return v

    # 1d6+2 crit → two d6 then +2 once. Faces 4 and 5 → 4+5+2=11
    roller = DiceRoller(Seq([4, 5]))  # type: ignore[arg-type]
    result = roller.roll("1d6+2", critical=True)
    assert result.faces == [4, 5]
    assert result.modifier == 2
    assert result.total == 11


def test_natural_1_and_20_flags():
    class Seq:
        def __init__(self, values):
            self.values = list(values)
            self.i = 0

        def randint(self, a, b):
            v = self.values[self.i]
            self.i += 1
            return v

    r20 = DiceRoller(Seq([20]))  # type: ignore[arg-type]
    crit = r20.roll_d20(5)
    assert crit.is_crit and not crit.is_fumble and crit.total == 25

    r1 = DiceRoller(Seq([1]))  # type: ignore[arg-type]
    fumble = r1.roll_d20(5)
    assert fumble.is_fumble and not fumble.is_crit


def _fighter(name: str, team: str, *, dex: int = 12) -> Entity:
    return Entity(
        name=name,
        team=team,
        max_hp=15,
        ac=14,
        stats=Stats(strength=14, dexterity=dex, constitution=12),
        proficiency_bonus=2,
        actions=[
            Action(
                name="Удар",
                action_type=ActionType.ACTION,
                ability=Ability.STR,
                damage_formula="1d6+2",
                damage_type=DamageType.SLASHING,
            )
        ],
    )


def test_initiative_order_uses_dex_mod():
    a = _fighter("A", "t1", dex=10)  # mod 0
    b = _fighter("B", "t2", dex=18)  # mod +4

    class Seq:
        def __init__(self):
            self.i = 0
            # First entity A rolls 10, then B rolls 10 → B wins on total 14 vs 10
            self.vals = [10, 10]

        def randint(self, lo, hi):
            v = self.vals[self.i]
            self.i += 1
            return v

    engine = CombatEngine([a, b], rng_seed=0)
    engine.dice.rng = Seq()  # type: ignore[assignment]
    engine.start()
    assert engine.initiative_order[0] is b
    assert b.initiative == 14
    assert a.initiative == 10
    assert any(e.type == "InitiativeRolled" for e in engine.event_log)


def test_initiative_tracker_orders_alive_then_dead():
    a = _fighter("A", "t1", dex=18)
    b = _fighter("B", "t2", dex=10)
    engine = CombatEngine([a, b], rng_seed=1)
    engine.start()
    # Force known order: A then B
    engine.initiative_order = [a, b]
    tracker = engine.initiative_tracker()
    assert tracker == [a, b]

    a.hp = 0
    a.is_permanently_dead = True
    assert not a.is_alive
    tracker2 = engine.initiative_tracker()
    assert tracker2 == [b, a]
    assert tracker2[0] is b and tracker2[-1] is a


def test_execute_action_hit_and_miss_and_economy():
    attacker = _fighter("Hero", "good")
    target = _fighter("Orc", "bad")
    target.ac = 30  # hard to hit unless crit

    engine = CombatEngine([attacker, target], rng_seed=7)
    engine.start()
    # Ensure hero acts first
    engine.initiative_order = [attacker, target]
    engine.turn_index = 0
    engine.round_number = 1
    attacker.resources.reset(30)

    action = attacker.actions[0]
    ok = engine.execute_action(attacker, action, target)
    assert ok is True
    assert attacker.resources.action is False
    # Second action same turn should fail (no action left)
    assert engine.execute_action(attacker, action, target) is False
    assert any(e.type == "ActionFailed" for e in engine.event_log)


def test_natural_1_always_misses_even_high_bonus():
    attacker = _fighter("Hero", "good")
    target = _fighter("Orc", "bad")
    target.ac = 5

    class Seq:
        def __init__(self):
            self.n = 0

        def randint(self, a, b):
            # initiative rolls then attack d20=1
            self.n += 1
            if self.n <= 2:
                return 10
            return 1

    engine = CombatEngine([attacker, target], rng_seed=0)
    engine.dice.rng = Seq()  # type: ignore[assignment]
    engine.start()
    engine.initiative_order = [attacker, target]
    engine.turn_index = 0
    attacker.resources.reset(30)
    engine.execute_action(attacker, attacker.actions[0], target)
    attacks = [e for e in engine.event_log if e.type == "AttackRolled"]
    assert attacks
    assert attacks[-1].payload["is_fumble"] is True
    assert attacks[-1].payload["hit"] is False
    assert target.hp == target.max_hp


def test_poisoned_imposes_disadvantage_mode():
    ent = _fighter("Sick", "t")
    ent.add_condition(Condition.POISONED, 2)
    adv, dis = ent.attack_roll_mode_counts()
    assert dis >= 1
    roller = DiceRoller()
    mode = roller.resolve_mode(adv, dis)
    assert mode is RollMode.DISADVANTAGE


def test_stunned_skips_turn():
    hero = _fighter("Hero", "good")
    foe = _fighter("Foe", "bad")
    hero.add_condition(Condition.STUNNED, 1)
    engine = CombatEngine([hero, foe], rng_seed=1)
    engine.start()
    engine.initiative_order = [hero, foe]
    engine.turn_index = 0
    engine._begin_turn(hero)
    assert any(e.type == "TurnSkipped" for e in engine.event_log)
    assert hero.can_act() is False


def test_combat_ends_when_team_wiped():
    hero = _fighter("Hero", "good")
    goblin = _fighter("Gob", "bad")
    goblin.max_hp = 1
    goblin.hp = 1
    goblin.ac = 5

    class Seq:
        def __init__(self):
            self.i = 0
            # init 15, 5 then attack 19, damage 6
            self.vals = [15, 5, 19, 6]

        def randint(self, a, b):
            v = self.vals[min(self.i, len(self.vals) - 1)]
            self.i += 1
            return v

    engine = CombatEngine([hero, goblin], rng_seed=0)
    engine.dice.rng = Seq()  # type: ignore[assignment]
    engine.start()
    # Hero should be first (15 > 5)
    assert engine.current_actor is hero
    engine.execute_action(hero, hero.actions[0], goblin)
    assert not goblin.is_alive
    assert engine.is_finished
    assert engine.winning_team == "good"
    assert any(e.type == "EntityDied" for e in engine.event_log)
    assert any(e.type == "CombatEnded" for e in engine.event_log)


def test_run_to_completion_demo_seed():
    from demo import goblin, warrior

    engine = CombatEngine(
        [
            warrior("A", (0, 0)),
            warrior("B", (1, 0)),
            goblin("G1", (5, 5)),
            goblin("G2", (6, 5)),
        ],
        rng_seed=42,
    )
    result = engine.run_to_completion()
    assert result.winning_team in {"Герои", "Гоблины", None}
    assert result.rounds >= 1
    assert any(e.type == "CombatEnded" for e in result.events)
