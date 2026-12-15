"""Hit-chance math + procedural audio safe init."""

from __future__ import annotations

from combat_engine.dice import RollMode
from combat_engine.grid import BattleGrid
from combat_engine.hit_chance import (
    estimate_hit_chance,
    hit_chance_advantage,
    hit_chance_disadvantage,
    hit_chance_for_mode,
    hit_chance_normal,
    save_fail_chance,
)
from combat_engine.models import (
    Ability,
    Action,
    ActionType,
    Condition,
    DamageType,
    Entity,
    Stats,
)


def _fighter(name: str, team: str, pos: tuple[int, int], *, bonus_extra: int = 0) -> Entity:
    return Entity(
        name=name,
        team=team,
        max_hp=20,
        ac=15,
        stats=Stats(strength=16, dexterity=12, constitution=12),
        speed_cells=6,
        position=pos,
        proficiency_bonus=2,
        actions=[
            Action(
                name="Удар",
                action_type=ActionType.ACTION,
                ability=Ability.STR,
                attack_bonus_extra=bonus_extra,
                damage_formula="1d8+3",
                damage_type=DamageType.SLASHING,
                range_cells=1,
                is_attack=True,
            )
        ],
    )


def test_hit_chance_extremes_and_normal():
    # Need 20+ to hit AC 30 with +0 → only nat 20 → 5%
    assert abs(hit_chance_normal(bonus=0, ac=30) - 0.05) < 1e-9
    # Always hit except nat 1 when AC is very low vs high bonus
    assert abs(hit_chance_normal(bonus=20, ac=10) - 0.95) < 1e-9
    # AC 11 +0 → faces 10..20 hit but 1 miss, 20 hit → faces 10-20 = 11/20 = 55%
    # face 10+0=10 < 11 miss; 11..19 hit; 20 hit; 1 miss → 10/20 = 50%
    assert abs(hit_chance_normal(bonus=0, ac=11) - 0.50) < 1e-9


def test_advantage_better_than_normal_disadvantage_worse():
    n = hit_chance_normal(bonus=5, ac=15)
    a = hit_chance_advantage(bonus=5, ac=15)
    d = hit_chance_disadvantage(bonus=5, ac=15)
    assert a > n > d
    assert abs(hit_chance_for_mode(bonus=5, ac=15, mode=RollMode.ADVANTAGE) - a) < 1e-12
    assert abs(hit_chance_for_mode(bonus=5, ac=15, mode=RollMode.DISADVANTAGE) - d) < 1e-12


def test_dodging_imposes_disadvantage_in_estimate():
    grid = BattleGrid(8, 8)
    attacker = _fighter("A", "players", (1, 1))
    target = _fighter("B", "enemies", (2, 1))
    target.add_condition(Condition.DODGING, -1)
    est = estimate_hit_chance(attacker, attacker.actions[0], target, grid=grid)
    assert est.kind == "attack"
    assert est.mode == RollMode.DISADVANTAGE.value
    assert "DIS" in est.label
    plain = hit_chance_normal(
        bonus=attacker.actions[0].attack_bonus(attacker),
        ac=target.ac,
    )
    assert est.chance is not None and est.chance < plain


def test_cover_raises_effective_ac_for_ranged():
    grid = BattleGrid(10, 10, obstacles={(4, 2)})
    bow = Action(
        name="Лук",
        action_type=ActionType.ACTION,
        ability=Ability.DEX,
        damage_formula="1d6+2",
        damage_type=DamageType.PIERCING,
        range_cells=6,
        is_attack=True,
        tags=["ranged"],
    )
    shooter = Entity(
        name="Лучник",
        team="players",
        max_hp=12,
        ac=14,
        stats=Stats(dexterity=16),
        speed_cells=6,
        position=(1, 2),
        proficiency_bonus=2,
        actions=[bow],
    )
    target = _fighter("Мишень", "enemies", (7, 2))
    assert grid.get_cover_bonus(shooter.position, target.position) == 2
    est = estimate_hit_chance(shooter, bow, target, grid=grid)
    assert est.cover_bonus == 2
    assert "Укрытие" in est.label


def test_save_and_heal_previews():
    mage = _fighter("Маг", "players", (0, 0))
    mage.actions = [
        Action(
            name="Огонь",
            action_type=ActionType.ACTION,
            ability=Ability.INT,
            damage_formula="3d6",
            damage_type=DamageType.FIRE,
            range_cells=2,
            aoe_radius=1,
            save_ability=Ability.DEX,
            is_attack=False,
            tags=["aoe"],
        ),
        Action(
            name="Зелье",
            action_type=ActionType.BONUS_ACTION,
            ability=Ability.WIS,
            damage_formula="2d4+2",
            damage_type=DamageType.NONE,
            range_cells=1,
            is_attack=False,
            tags=["heal"],
        ),
    ]
    mage.stats = Stats(intelligence=16)
    foe = _fighter("Враг", "enemies", (1, 0))
    save_est = estimate_hit_chance(mage, mage.actions[0], foe)
    assert save_est.kind == "save"
    assert "DC" in save_est.label
    assert save_est.chance is not None
    heal_est = estimate_hit_chance(mage, mage.actions[1], mage)
    assert heal_est.kind == "heal"
    assert "HEAL" in heal_est.label


def test_save_fail_chance_monotonic():
    assert save_fail_chance(modifier=0, dc=30) == 1.0
    assert save_fail_chance(modifier=0, dc=1) == 0.0
    assert save_fail_chance(modifier=5, dc=15) < save_fail_chance(modifier=0, dc=15)


def test_audio_dummy_init_without_crash(monkeypatch):
    """Force mixer failure → CombatAudio stays quiet, no exception."""
    import ui_pygame.audio as audio_mod

    class Boom:
        def get_init(self):
            return None

        def init(self, *a, **k):
            raise RuntimeError("no audio device")

    class FakePygame:
        mixer = Boom()

    monkeypatch.setitem(__import__("sys").modules, "pygame", FakePygame())
    # Reset singleton
    audio_mod._AUDIO = None
    bank = audio_mod.CombatAudio()
    assert bank.available is False
    bank.play("melee_hit")  # no-op
    bank.handle_combat_event("AttackRolled", {"hit": True})
    bank.toggle_mute()
    audio_mod._AUDIO = None


def test_audio_generators_when_mixer_ok():
    """If pygame mixer works in this environment, sounds are created."""
    import pygame

    from ui_pygame.audio import CombatAudio

    pygame.init()
    try:
        bank = CombatAudio()
        if bank.available:
            assert "melee_hit" in bank._sounds
            assert "heal" in bank._sounds
            bank.play("miss")
    finally:
        pass
