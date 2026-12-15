"""Scenario cast sprites and character catalog."""

from __future__ import annotations

import pygame

pygame.init()

from game.gameplay.characters_catalog import (
    character_ids,
    get_character,
    sheet_from_character,
)
from game.gfx.character_sprites import get_sprite, get_sprite_for_character
from game.gfx.race_models import get_race_model


def test_cast_covers_key_npcs_and_enemies():
    ids = set(character_ids())
    for needed in (
        "ismark",
        "ireena",
        "arik",
        "donavich",
        "rose",
        "thorn",
        "zombie",
        "wolf",
        "animated_armor",
        "shadow",
    ):
        assert needed in ids
    ismark = get_character("ismark")
    assert ismark.race_id == "human"
    assert ismark.class_id == "warrior"
    assert "sword" in ismark.appearance.features  # type: ignore[union-attr]
    ireena = get_character("ireena")
    assert ireena.class_id == "noble"
    assert get_character("armor_hazard").name == "Оживший доспех"


def test_companion_sheet_from_cast():
    sheet = sheet_from_character("ismark")
    assert sheet.companion_id == "ismark"
    assert sheet.hp == sheet.max_hp == 22
    assert "longsword" in sheet.combat_action_ids


def test_sprites_differ_by_race_and_cast():
    human = get_race_model("human", scale=2, class_id="warrior")
    elf = get_race_model("elf", scale=2, class_id="ranger")
    h = human.frame(facing_right=True, moving=False, phase=0)
    e = elf.frame(facing_right=True, moving=False, phase=0)
    assert pygame.image.tostring(h, "RGBA") != pygame.image.tostring(e, "RGBA")

    ismark = get_sprite_for_character("ismark", scale=2)
    ireena = get_sprite_for_character("ireena", scale=2)
    wolf = get_sprite_for_character("wolf", scale=2)
    broom = get_sprite_for_character("animated_broom", scale=2)
    assert ismark and ireena and wolf and broom
    frames = [
        ismark.frame(facing_right=True, moving=False, phase=0),
        ireena.frame(facing_right=True, moving=False, phase=0),
        wolf.frame(facing_right=True, moving=False, phase=0),
        broom.frame(facing_right=True, moving=False, phase=0),
    ]
    encoded = [pygame.image.tostring(f, "RGBA") for f in frames]
    assert len(set(encoded)) == 4


def test_playable_class_gear_sprites():
    mage = get_sprite("human", "mage", 2, features=("staff", "robe"))
    barb = get_sprite("dwarf", "barbarian", 2, features=("axe", "muscle"))
    from game.gfx.character_sprites import encode_pc_visual, get_sprite_for_visual

    tiefling = get_sprite_for_visual(encode_pc_visual("tiefling", "rogue"), scale=2)
    assert tiefling is not None
    assert tiefling.spec.race_id == "tiefling"
    assert tiefling.spec.class_id == "rogue"
    assert mage.frame(facing_right=True, moving=False, phase=0).get_width() > 0
    assert barb.frame(facing_right=True, moving=False, phase=0).get_width() > 0
