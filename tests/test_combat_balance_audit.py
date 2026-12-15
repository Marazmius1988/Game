"""Regression: playable classes have usable to-hit and class kit first."""

from __future__ import annotations

from combat_engine.hit_chance import hit_chance_normal
from combat_engine.loader import ContentLibrary
from game.characters.builder import build_character
from game.gameplay.combat_bridge import entity_from_sheet
from game.gameplay.party import PartyState


def _primary_attack(ent):
    return next(a for a in ent.actions if a.is_attack)


def test_playable_classes_hit_armor_at_least_half():
    lib = ContentLibrary()
    for cid in ("mage", "warrior", "rogue", "cleric", "barbarian", "ranger"):
        sheet = build_character("human", cid, name=cid)
        party = PartyState()
        if sheet.equipped_weapon_id:
            party.inventory.add(sheet.equipped_weapon_id, 1)
        ent = entity_from_sheet(sheet, party=party, position=(1, 1), library=lib)
        attack = _primary_attack(ent)
        bonus = attack.attack_bonus(ent)
        hit14 = hit_chance_normal(bonus=bonus, ac=14)
        assert bonus >= 4, f"{cid} bonus {bonus} too low for {attack.name}"
        assert hit14 >= 0.5, f"{cid} hit% vs AC14 = {hit14:.0%} ({attack.name} +{bonus})"


def test_warrior_defaults_to_longsword_not_shortsword():
    lib = ContentLibrary()
    sheet = build_character("human", "warrior")
    ent = entity_from_sheet(sheet, party=PartyState(), position=(1, 1), library=lib)
    assert ent.actions[0].name == "Длинный меч"
    assert ent.actions[0].attack_bonus(ent) == 5  # STR 16 + prof 2


def test_mage_defaults_to_fire_bolt():
    lib = ContentLibrary()
    sheet = build_character("human", "mage")
    ent = entity_from_sheet(sheet, party=PartyState(), position=(1, 1), library=lib)
    assert ent.actions[0].name == "Огненный снаряд"
    assert ent.actions[0].attack_bonus(ent) == 5


def test_companions_still_stronger_or_equal_to_fresh_hero():
    """Ismark STR 16 / +5 stays the reference tank companion."""
    lib = ContentLibrary()
    hero = entity_from_sheet(
        build_character("human", "warrior"), party=PartyState(), position=(1, 1), library=lib
    )
    from game.gameplay.companions import sheet_from_companion

    ismark = sheet_from_companion("ismark")
    ment = entity_from_sheet(ismark, party=PartyState(), position=(2, 2), library=lib)
    h_bonus = _primary_attack(hero).attack_bonus(hero)
    m_bonus = _primary_attack(ment).attack_bonus(ment)
    assert h_bonus == m_bonus == 5
