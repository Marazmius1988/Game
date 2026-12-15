"""PartyState ↔ combat_engine synchronization."""

from __future__ import annotations

from game.characters.stats import AbilityScores, CharacterSheet
from game.gameplay.combat_bridge import (
    apply_battle_result,
    build_campaign_combat,
    entity_from_sheet,
    monster_rewards_for,
)
from game.gameplay.encounters import ENCOUNTERS
from game.gameplay.party import PartyState
from combat_engine.loader import PLAYER_TEAM


def _warrior(*, hp: int = 12, max_hp: int = 20) -> CharacterSheet:
    return CharacterSheet(
        name="Алёна",
        class_id="warrior",
        class_name="Воин",
        race_name="Человек",
        level=1,
        max_hp=max_hp,
        hp=hp,
        armor_class=16,
        attack_ability="str",
        abilities=AbilityScores(str=16, dex=12, con=14, int=10, wis=11, cha=10),
        equipped_weapon_id="shortsword",
    )


def test_entity_from_sheet_keeps_custom_stats_and_hp():
    sheet = _warrior(hp=7, max_hp=18)
    party = PartyState()
    party.inventory.add("shortsword", 1)
    party.inventory.add("potion_healing", 2)
    ent = entity_from_sheet(sheet, party=party, position=(1, 1))
    assert ent.name == "Алёна"
    assert ent.hp == 7
    assert ent.max_hp == 18
    assert ent.ac == 16
    assert ent.stats.strength == 16
    assert ent.proficiency_bonus == 2
    names = [a.name for a in ent.actions]
    assert any("меч" in n.lower() or n == "Короткий меч" or "Длинный" in n for n in names)
    assert any("Зелье" in n for n in names)


def test_entity_from_sheet_keeps_tiefling_visual():
    from game.gfx.character_sprites import get_sprite_for_visual, parse_pc_visual

    sheet = _warrior(hp=12, max_hp=20)
    sheet.race_id = "tiefling"
    sheet.race_name = "Тифлинг"
    sheet.class_id = "warrior"
    party = PartyState()
    party.inventory.add("shortsword", 1)
    ent = entity_from_sheet(sheet, party=party, position=(2, 2))
    assert ent.visual_id.startswith("pc:tiefling:")
    parsed = parse_pc_visual(ent.visual_id)
    assert parsed == ("tiefling", "warrior")
    spr = get_sprite_for_visual(ent.visual_id, scale=2)
    assert spr is not None
    assert spr.spec.race_id == "tiefling"


def test_monster_rewards_defaults_and_zombie_loot():
    z = monster_rewards_for("zombie")
    assert z.xp_reward == 50
    assert z.gold_reward_max >= z.gold_reward_min
    assert "shop_torch" in z.loot_table
    missing = monster_rewards_for("totally_unknown_mob")
    assert missing.xp_reward == 0
    assert missing.loot_table == []


def test_victory_syncs_hp_gold_xp_and_consumables():
    sheet = _warrior(hp=10, max_hp=20)
    party = PartyState()
    party.inventory.add("shortsword", 1)
    party.inventory.add("potion_healing", 1)
    party.inventory.copper = 1000
    party.xp = 0

    engine, _grid, entities, monster_ids = build_campaign_combat(
        ENCOUNTERS["strahd_zombie_0"],
        party,
        sheet,
        rng_seed=7,
    )
    hero = next(e for e in entities if e.team == PLAYER_TEAM)
    # Simulate damage + potion heal event
    hero.hp = 3
    from combat_engine import events as ev

    engine.event_bus.emit(
        ev.healed(
            source_id=hero.id,
            source_name=hero.name,
            target_id=hero.id,
            target_name=hero.name,
            amount=5,
            formula="2d4+2",
            target_hp=8,
        )
    )
    hero.hp = 8
    engine._finish(PLAYER_TEAM)  # noqa: SLF001

    result = apply_battle_result(
        party=party,
        sheets=[sheet],
        engine=engine,
        monster_ids=monster_ids,
        rng_seed=7,
    )
    assert result.won
    assert sheet.hp == 8
    assert party.xp == result.xp_gained
    assert result.xp_gained >= 50
    assert party.inventory.copper >= 1000  # gold may be 0..max
    assert party.inventory.count("potion_healing") == 0  # consumed
    assert any("Победа" in line for line in result.lines)


def test_defeat_keeps_sheet_alive():
    sheet = _warrior(hp=10, max_hp=20)
    party = PartyState()
    engine, _grid, entities, monster_ids = build_campaign_combat(
        ENCOUNTERS["broom_hazard"],
        party,
        sheet,
        rng_seed=1,
    )
    hero = next(e for e in entities if e.team == PLAYER_TEAM)
    hero.hp = 0
    engine._finish("Монстры")  # noqa: SLF001
    result = apply_battle_result(
        party=party,
        sheets=[sheet],
        engine=engine,
        monster_ids=monster_ids,
        rng_seed=1,
    )
    assert not result.won
    assert sheet.hp >= 1
    assert result.xp_gained == 0
