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
    warrior = get_sprite("human", "warrior", 2, features=("sword", "shield"))
    rogue = get_sprite("human", "rogue", 2, features=("dagger", "hood"))
    from game.gfx.character_sprites import encode_pc_visual, get_sprite_for_visual

    tiefling = get_sprite_for_visual(encode_pc_visual("tiefling", "rogue"), scale=2)
    assert tiefling is not None
    assert tiefling.spec.race_id == "tiefling"
    assert tiefling.spec.class_id == "rogue"
    frames = [
        mage.frame(facing_right=True, moving=False, phase=0),
        barb.frame(facing_right=True, moving=False, phase=0),
        warrior.frame(facing_right=True, moving=False, phase=0),
        rogue.frame(facing_right=True, moving=False, phase=0),
    ]
    encoded = [pygame.image.tostring(f, "RGBA") for f in frames]
    assert len(set(encoded)) == 4


def test_prop_icons_match_names():
    from game.gfx.prop_icons import draw_named_prop

    surf = pygame.Surface((64, 64), pygame.SRCALPHA)
    draw_named_prop(surf, name="Бокал вина", obj_id="wine_cup", kind="prop", px=0, py=0, ts=32)
    glass = pygame.image.tostring(surf, "RGBA")
    surf2 = pygame.Surface((64, 64), pygame.SRCALPHA)
    draw_named_prop(surf2, name="Очаг", obj_id="hearth", kind="prop", px=0, py=0, ts=32)
    hearth = pygame.image.tostring(surf2, "RGBA")
    assert glass != hearth
    assert any(px != 0 for px in glass)


def test_chairs_by_fireplace_are_not_hearth_sprite():
    from game.gfx.prop_icons import draw_named_prop

    chairs = pygame.Surface((64, 64), pygame.SRCALPHA)
    hearth = pygame.Surface((64, 64), pygame.SRCALPHA)
    draw_named_prop(
        chairs, name="Кресла у камина", obj_id="dh_den", kind="prop", px=0, py=0, ts=48
    )
    draw_named_prop(hearth, name="Очаг", obj_id="dh_hearth", kind="prop", px=0, py=0, ts=48)
    assert pygame.image.tostring(chairs, "RGBA") != pygame.image.tostring(hearth, "RGBA")


def test_story_props_have_distinct_icons():
    from game.gfx.prop_icons import draw_named_prop

    names = [
        ("Детский уголок", "children_remains"),
        ("Игрушки у стены", "dh_attic_toys"),
        ("Сундук с тряпьём", "dh_attic_trunk"),
        ("Обеденный стол", "dh_dining"),
        ("Алтарь культа", "cult_altar"),
        ("Ритуальный круг", "dh_ritual"),
    ]
    dumps = []
    for name, oid in names:
        surf = pygame.Surface((64, 64), pygame.SRCALPHA)
        draw_named_prop(surf, name=name, obj_id=oid, kind="prop", px=0, py=0, ts=48)
        dumps.append(pygame.image.tostring(surf, "RGBA"))
    assert len(set(dumps)) == len(dumps)


def test_ritual_circle_is_not_person_placeholder():
    from game.gfx.interiors import draw_interior_object
    from game.world.interior import InteriorObject

    ts = 48
    surf = pygame.Surface((ts, ts), pygame.SRCALPHA)
    obj = InteriorObject(
        id="dh_ritual",
        kind="npc",
        name="Ритуальный круг",
        x=0,
        y=0,
        blocks=True,
        examine="test",
    )
    draw_interior_object(surf, obj, style="crypt", ts=ts, font=None, show_label=False)
    # Person placeholder used blue torso (90,150,200) + skin head — must not dominate
    blueish = 0
    crimsonish = 0
    for y in range(ts):
        for x in range(ts):
            r, g, b, a = surf.get_at((x, y))
            if a < 8:
                continue
            if b > 150 and r < 120 and g < 180:
                blueish += 1
            if r > 90 and g < 90 and b < 100:
                crimsonish += 1
    assert crimsonish > blueish
    assert blueish < 40
