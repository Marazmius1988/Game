"""Race/class catalog and character builder."""

from game.characters.builder import build_character
from game.characters.catalog import load_classes, load_playable_classes, load_playable_races, load_races


def test_catalog_contains_expected_options():
    race_ids = {r.id for r in load_races()}
    class_ids = {c.id for c in load_classes()}
    assert {"human", "tiefling", "gnome", "elf", "dwarf", "half_elf", "halfling"} <= race_ids
    assert {"mage", "warrior", "rogue", "cleric", "barbarian", "ranger"} <= class_ids
    # Non-playable cast races/classes exist for NPCs/enemies
    assert "vistani" in race_ids and not next(r for r in load_races() if r.id == "vistani").playable
    assert "noble" in class_ids and not next(c for c in load_classes() if c.id == "noble").playable


def test_playable_filters_out_npc_only():
    playable_races = {r.id for r in load_playable_races()}
    playable_classes = {c.id for c in load_playable_classes()}
    assert "human" in playable_races
    assert "vistani" not in playable_races
    assert "undead" not in playable_races
    assert "warrior" in playable_classes
    assert "noble" not in playable_classes
    assert "monster" not in playable_classes


def test_human_warrior_uses_primary_array():
    sheet = build_character("human", "warrior")
    # Base STR 15 CON 14 DEX 13 + human +1 all
    assert sheet.abilities.str == 16
    assert sheet.abilities.con == 15
    assert sheet.abilities.dex == 13  # base 12 + human
    assert sheet.abilities.int == 11
    assert sheet.race_name == "Человек"
    assert sheet.class_name == "Воин"
    # d10 + CON mod(+2) → 12
    assert sheet.max_hp == 12
    assert sheet.armor_class == 14
    assert sheet.attack_ability == "str"
    assert sheet.equipped_weapon_id == ""


def test_tiefling_mage_hp_and_attack():
    sheet = build_character("tiefling", "mage")
    # INT 15+1, CHA 10+2, CON 14, DEX 13
    assert sheet.abilities.int == 16
    assert sheet.abilities.cha == 12
    assert sheet.abilities.con == 14
    assert sheet.abilities.str == 14  # caster backup melee
    # d6 + CON(+2) → 8
    assert sheet.max_hp == 8
    assert sheet.attack_ability == "int"
    # AC 10 + DEX(+1)
    assert sheet.armor_class == 11
    assert sheet.equipped_weapon_id == ""


def test_gnome_rogue_ac_uses_dex():
    sheet = build_character("gnome", "rogue")
    # DEX 15, CON 14+1, INT 10+2
    assert sheet.abilities.dex == 15
    assert sheet.abilities.int == 12
    assert sheet.abilities.con == 15
    # d8 + CON(+2) → 10
    assert sheet.max_hp == 10
    # AC 11 + DEX(+2)
    assert sheet.armor_class == 13
    assert sheet.color == (80, 190, 120)


def test_elf_ranger_and_dwarf_cleric_build():
    elf = build_character("elf", "ranger")
    assert elf.abilities.dex == 17  # 15+2
    assert elf.class_name == "Следопыт"
    dwarf = build_character("dwarf", "cleric")
    assert dwarf.abilities.con == 16  # 14+2
    assert dwarf.abilities.wis == 15
    assert dwarf.class_name == "Жрец"
    assert dwarf.max_hp == 11  # d8 + CON mod(+3)
