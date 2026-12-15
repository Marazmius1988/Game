"""Death saving throws (D&D 5e SRD MVP)."""

from __future__ import annotations

from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid
from combat_engine.loader import ENEMY_TEAM, PLAYER_TEAM
from combat_engine.models import (
    Ability,
    Action,
    ActionType,
    Condition,
    DamageType,
    Entity,
    Stats,
)


def _stats(**kw) -> Stats:
    base = dict(strength=10, dexterity=10, constitution=10, intelligence=10, wisdom=10, charisma=10)
    base.update(kw)
    return Stats(**base)


def _hero(name: str, pos: tuple[int, int], *, hp: int = 20) -> Entity:
    return Entity(
        name=name,
        team=PLAYER_TEAM,
        max_hp=hp,
        hp=hp,
        ac=14,
        stats=_stats(dexterity=12),
        position=pos,
        uses_death_saves=True,
        actions=[
            Action(
                name="Удар",
                ability=Ability.STR,
                damage_formula="1d8+3",
                damage_type=DamageType.SLASHING,
            )
        ],
    )


def _monster(name: str, pos: tuple[int, int], *, hp: int = 15) -> Entity:
    return Entity(
        name=name,
        team=ENEMY_TEAM,
        max_hp=hp,
        hp=hp,
        ac=10,
        stats=_stats(),
        position=pos,
        uses_death_saves=False,
        actions=[
            Action(
                name="Укус",
                ability=Ability.STR,
                damage_formula="1d6+2",
                damage_type=DamageType.PIERCING,
            )
        ],
    )


def _heal_action() -> Action:
    return Action(
        name="Лечение",
        action_type=ActionType.ACTION,
        ability=Ability.WIS,
        damage_formula="1d4+3",
        damage_type=DamageType.NONE,
        is_attack=False,
        range_cells=6,
    )


def test_hero_downs_monster_dies_at_zero():
    hero = _hero("Герой", (1, 1))
    mob = _monster("Гоблин", (2, 1), hp=5)
    engine = CombatEngine([hero, mob], grid=BattleGrid(6, 6), rng_seed=1)
    engine.start()
    while engine.current_actor is not hero and not engine.is_finished:
        engine.advance()
    # Force lethal damage via engine helper
    engine._deal_damage(mob, 20, source=hero, damage_type="slashing", formula="20")  # noqa: SLF001
    assert mob.is_permanently_dead
    assert not mob.is_alive
    assert any(e.type == "EntityDied" for e in engine.event_bus.events)

    engine._deal_damage(hero, 999, source=mob, damage_type="piercing", formula="999")  # noqa: SLF001
    assert (hero.hp or 0) == 0
    assert hero.has_condition(Condition.UNCONSCIOUS)
    assert not hero.is_permanently_dead
    assert hero.is_alive
    assert not hero.is_active_in_combat
    assert any(e.type == "EntityDowned" for e in engine.event_bus.events)


def test_three_successes_stabilize():
    hero = _hero("Герой", (0, 0), hp=1)
    mob = _monster("Моб", (5, 5), hp=50)
    engine = CombatEngine([hero, mob], grid=BattleGrid(8, 8), rng_seed=0)
    engine.start()
    engine._deal_damage(hero, 10, source=mob)  # noqa: SLF001
    assert hero.has_condition(Condition.UNCONSCIOUS)

    # Force three successful death saves (faces 10+)
    for face in (12, 15, 18):
        # Monkey-patch next d20
        original = engine.dice.roll_d20

        def _roll(bonus=0, mode=None, _face=face):
            from combat_engine.dice import RollMode, RollResult

            return RollResult(
                total=_face + bonus,
                faces=[_face],
                d20_raw=_face,
                all_d20=(_face,),
                mode=RollMode.NORMAL,
                is_crit=False,
                is_fumble=False,
            )

        engine.dice.roll_d20 = _roll  # type: ignore[method-assign]
        engine._roll_death_save(hero)  # noqa: SLF001
        engine.dice.roll_d20 = original  # type: ignore[method-assign]

    assert hero.is_stabilized
    assert hero.death_save_successes >= 3
    assert not hero.is_permanently_dead
    assert hero.has_condition(Condition.UNCONSCIOUS)


def test_three_failures_kill():
    hero = _hero("Герой", (0, 0))
    mob = _monster("Моб", (5, 5), hp=50)
    engine = CombatEngine([hero, mob], grid=BattleGrid(8, 8), rng_seed=0)
    engine.start()
    engine._deal_damage(hero, 30, source=mob)  # noqa: SLF001

    for face in (2, 3, 4):
        original = engine.dice.roll_d20

        def _roll(bonus=0, mode=None, _face=face):
            from combat_engine.dice import RollMode, RollResult

            return RollResult(
                total=_face,
                faces=[_face],
                d20_raw=_face,
                all_d20=(_face,),
                mode=RollMode.NORMAL,
            )

        engine.dice.roll_d20 = _roll  # type: ignore[method-assign]
        engine._roll_death_save(hero)  # noqa: SLF001
        engine.dice.roll_d20 = original  # type: ignore[method-assign]

    assert hero.is_permanently_dead
    assert not hero.is_alive
    assert hero.death_save_failures >= 3


def test_nat20_revives_and_nat1_double_fail():
    hero = _hero("Герой", (1, 1))
    mob = _monster("Моб", (5, 5), hp=50)
    engine = CombatEngine([hero, mob], grid=BattleGrid(8, 8), rng_seed=0)
    engine.start()
    engine._deal_damage(hero, 30, source=mob)  # noqa: SLF001

    # Nat 1 → +2 failures
    original = engine.dice.roll_d20

    def _roll1(bonus=0, mode=None):
        from combat_engine.dice import RollMode, RollResult

        return RollResult(
            total=1, faces=[1], d20_raw=1, all_d20=(1,), mode=RollMode.NORMAL, is_fumble=True
        )

    engine.dice.roll_d20 = _roll1  # type: ignore[method-assign]
    engine._roll_death_save(hero)  # noqa: SLF001
    assert hero.death_save_failures == 2
    engine.dice.roll_d20 = original  # type: ignore[method-assign]

    # Nat 20 → revive
    def _roll20(bonus=0, mode=None):
        from combat_engine.dice import RollMode, RollResult

        return RollResult(
            total=20, faces=[20], d20_raw=20, all_d20=(20,), mode=RollMode.NORMAL, is_crit=True
        )

    engine.dice.roll_d20 = _roll20  # type: ignore[method-assign]
    engine._roll_death_save(hero)  # noqa: SLF001
    engine.dice.roll_d20 = original  # type: ignore[method-assign]

    assert hero.hp == 1
    assert not hero.has_condition(Condition.UNCONSCIOUS)
    assert hero.death_save_failures == 0
    assert hero.can_act()
    assert any(
        e.type == "DeathSaveRolled" and e.payload.get("revived_with_1hp")
        for e in engine.event_bus.events
    )


def test_heal_clears_unconscious():
    hero = _hero("Герой", (1, 1))
    cleric = _hero("Жрец", (1, 2))
    cleric.actions = [_heal_action()]
    mob = _monster("Моб", (5, 5), hp=50)
    engine = CombatEngine([hero, cleric, mob], grid=BattleGrid(8, 8), rng_seed=2)
    engine.start()
    engine._deal_damage(hero, 40, source=mob)  # noqa: SLF001
    assert hero.has_condition(Condition.UNCONSCIOUS)
    hero.death_save_failures = 2

    while engine.current_actor is not cleric and not engine.is_finished:
        engine.advance()
    ok = engine.execute_action(cleric, cleric.actions[0], target=hero)
    assert ok
    assert (hero.hp or 0) > 0
    assert not hero.has_condition(Condition.UNCONSCIOUS)
    assert hero.death_save_failures == 0
    assert hero.is_active_in_combat


def test_tpk_when_all_heroes_unconscious():
    h1 = _hero("А", (0, 0), hp=5)
    h2 = _hero("Б", (0, 1), hp=5)
    mob = _monster("Моб", (3, 3), hp=40)
    engine = CombatEngine([h1, h2, mob], grid=BattleGrid(8, 8), rng_seed=1)
    engine.start()
    engine._deal_damage(h1, 20, source=mob)  # noqa: SLF001
    engine._deal_damage(h2, 20, source=mob)  # noqa: SLF001
    assert h1.has_condition(Condition.UNCONSCIOUS)
    assert h2.has_condition(Condition.UNCONSCIOUS)
    assert engine.is_finished
    assert engine.winning_team == ENEMY_TEAM


def test_damage_while_down_adds_failures():
    hero = _hero("Герой", (1, 1))
    mob = _monster("Моб", (2, 1), hp=50)
    engine = CombatEngine([hero, mob], grid=BattleGrid(6, 6), rng_seed=1)
    engine.start()
    engine._deal_damage(hero, 30, source=mob)  # noqa: SLF001
    assert hero.death_save_failures == 0
    engine._deal_damage(hero, 5, source=mob, critical=False)  # noqa: SLF001
    assert hero.death_save_failures == 1
    engine._deal_damage(hero, 5, source=mob, critical=True)  # noqa: SLF001
    assert hero.death_save_failures == 3
    assert hero.is_permanently_dead
