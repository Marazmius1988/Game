"""Mage AOE saves, Rogue sneak attack, Fighter second wind."""

from __future__ import annotations

from combat_engine.dice import DiceRoller
from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid
from combat_engine.loader import ContentLibrary, ENEMY_TEAM, PLAYER_TEAM
from combat_engine.models import Ability, Action, ActionType, DamageType, Entity, Stats


def _stats(**kwargs) -> Stats:
    base = dict(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10)
    base.update(kwargs)
    return Stats(**base)


def _mob(name: str, team: str, pos: tuple[int, int], *, hp: int = 30, ac: int = 10, **stat_kw) -> Entity:
    return Entity(
        name=name,
        team=team,
        max_hp=hp,
        hp=hp,
        ac=ac,
        stats=_stats(**stat_kw),
        position=pos,
        proficiency_bonus=2,
        actions=[],
    )


def test_aoe_save_half_and_full_damage():
    lib = ContentLibrary()
    burning = lib.actions["burning_hands"]
    assert burning.aoe_radius == 1
    assert burning.save_ability is Ability.DEX

    mage = Entity(
        name="Маг",
        team=PLAYER_TEAM,
        max_hp=12,
        ac=12,
        stats=_stats(intelligence=16, dexterity=14),
        position=(2, 2),
        proficiency_bonus=2,
        actions=[burning],
        level=1,
    )
    # DEX 10 → mod 0; with seed we control outcomes via DiceRoller injection
    foe_fail = _mob("Провал", ENEMY_TEAM, (3, 2), hp=40, dexterity=1)  # mod -5
    foe_save = _mob("Успех", ENEMY_TEAM, (3, 3), hp=40, dexterity=30)  # mod +10

    engine = CombatEngine([mage, foe_fail, foe_save], grid=BattleGrid(8, 8), rng_seed=1)
    engine.start()
    # Ensure mage acts first
    while engine.current_actor is not mage and not engine.is_finished:
        engine.advance()
    assert engine.current_actor is mage

    hp_fail_before = foe_fail.hp or 0
    hp_save_before = foe_save.hp or 0
    ok = engine.execute_action(mage, burning, target_pos=(3, 2))
    assert ok

    saves = engine.event_bus.of_type("SavingThrowRolled")
    assert len(saves) == 2
    aoe = engine.event_bus.of_type("AoeResolved")
    assert len(aoe) == 1
    assert aoe[0].payload["radius"] == 1

    save_payload = next(e for e in saves if e.payload["target_name"] == "Успех")
    fail_payload = next(e for e in saves if e.payload["target_name"] == "Провал")
    assert save_payload.payload["success"] is True
    assert fail_payload.payload["success"] is False

    dmg_by_name = {
        e.payload["target_name"]: e
        for e in engine.event_bus.of_type("DamageDealt")
        if e.payload["source_id"] == mage.id
    }
    assert "½" in dmg_by_name["Успех"].payload["formula"]
    assert "½" not in dmg_by_name["Провал"].payload["formula"]
    lost_fail = hp_fail_before - (foe_fail.hp or 0)
    lost_save = hp_save_before - (foe_save.hp or 0)
    assert lost_fail > 0
    assert lost_save >= 0
    assert lost_save <= lost_fail


def test_sneak_attack_with_ally_adjacent():
    dagger = Action(
        name="Кинжал",
        action_type=ActionType.ACTION,
        ability=Ability.DEX,
        damage_formula="1d4+3",
        damage_type=DamageType.PIERCING,
        range_cells=1,
        tags=["finesse", "sneak_attack_weapon"],
    )
    rogue = Entity(
        name="Плут",
        team=PLAYER_TEAM,
        max_hp=16,
        ac=14,
        stats=_stats(dexterity=16),
        position=(1, 1),
        actions=[dagger],
        traits=["sneak_attack"],
        level=1,
        proficiency_bonus=2,
    )
    ally = _mob("Союзник", PLAYER_TEAM, (3, 1), hp=20)
    enemy = _mob("Враг", ENEMY_TEAM, (2, 1), hp=40, ac=5)

    engine = CombatEngine([rogue, ally, enemy], grid=BattleGrid(6, 6), rng_seed=42)
    engine.start()
    while engine.current_actor is not rogue and not engine.is_finished:
        engine.advance()

    hp_before = enemy.hp or 0
    assert engine.execute_action(rogue, dagger, enemy)
    sneak = engine.event_bus.of_type("SneakAttackApplied")
    assert len(sneak) == 1
    assert sneak[0].payload["reason"] == "союзник рядом"
    assert (enemy.hp or 0) < hp_before - 3  # weapon + sneak


def test_sneak_attack_with_advantage():
    dagger = Action(
        name="Кинжал",
        action_type=ActionType.ACTION,
        ability=Ability.DEX,
        damage_formula="1d4+3",
        damage_type=DamageType.PIERCING,
        tags=["finesse", "light"],
    )
    rogue = Entity(
        name="Плут",
        team=PLAYER_TEAM,
        max_hp=16,
        ac=14,
        stats=_stats(dexterity=16),
        position=(1, 1),
        actions=[dagger],
        traits=["sneak_attack"],
        level=3,  # 2d6 sneak
        proficiency_bonus=2,
    )
    enemy = _mob("Враг", ENEMY_TEAM, (2, 1), hp=50, ac=5)
    from combat_engine.models import Condition

    enemy.add_condition(Condition.PRONE, 2)

    engine = CombatEngine([rogue, enemy], grid=BattleGrid(6, 6), rng_seed=7)
    engine.start()
    while engine.current_actor is not rogue and not engine.is_finished:
        engine.advance()

    assert engine.execute_action(rogue, dagger, enemy)
    sneak = engine.event_bus.of_type("SneakAttackApplied")
    assert len(sneak) == 1
    assert sneak[0].payload["reason"] == "преимущество"
    assert sneak[0].payload["formula"] == "2d6"


def test_second_wind_heals_fighter():
    lib = ContentLibrary()
    wind = lib.actions["second_wind"]
    fighter = Entity(
        name="Воин",
        team=PLAYER_TEAM,
        max_hp=22,
        hp=5,
        ac=18,
        stats=_stats(constitution=14, strength=16),
        position=(1, 1),
        actions=[wind],
        level=3,
        proficiency_bonus=2,
    )
    dummy = _mob("Враг", ENEMY_TEAM, (5, 5), hp=5)

    engine = CombatEngine([fighter, dummy], grid=BattleGrid(8, 8), rng_seed=3)
    engine.start()
    while engine.current_actor is not fighter and not engine.is_finished:
        engine.advance()

    assert fighter.hp == 5
    ok = engine.execute_action(fighter, wind, target=fighter)
    assert ok
    healed = engine.event_bus.of_type("Healed")
    assert len(healed) == 1
    assert healed[0].payload["formula"] == "1d10+3"
    assert (fighter.hp or 0) > 5
    # Cooldown blocks immediate reuse
    fighter.resources.bonus_action = True
    assert not engine.execute_action(fighter, wind, target=fighter)


def test_sneak_formula_scales_with_level():
    assert CombatEngine.sneak_attack_formula(1) == "1d6"
    assert CombatEngine.sneak_attack_formula(3) == "2d6"
    assert CombatEngine.sneak_attack_formula(5) == "3d6"
