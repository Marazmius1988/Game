"""Prologue + village story alignment polish."""

from __future__ import annotations

import pygame

from game.gameplay.dialogue import choose, start_dialogue
from game.gameplay.items_catalog import load_items
from game.gameplay.party import PartyState
from game.gameplay.quests import QuestLog
from game.world.interior import all_interiors, get_interior


def setup_module():
    pygame.init()
    pygame.display.set_mode((1, 1))
    all_interiors.cache_clear()
    load_items.cache_clear()


def _pick(view, text_substr: str, party: PartyState):
    for i, ch in enumerate(view.choices):
        if text_substr.lower() in ch.text.lower():
            return choose(view, i, party)
    raise AssertionError(f"no choice {text_substr!r} in {[c.text for c in view.choices]}")


def test_quest_stage_never_regresses():
    log = QuestLog()
    log.start("death_house", 1)
    log.set_stage("death_house", 4)
    assert log.active["death_house"] == 4
    assert log.set_stage("death_house", 2) == ""
    assert log.active["death_house"] == 4


def test_thorn_can_invite():
    party = PartyState()
    v = start_dialogue("thorn", party)
    v = _pick(v, "поможем", party)
    assert party.flag("death_house_invited")
    assert party.quests.is_active("death_house")


def test_cult_mask_is_inventory_item():
    assert any(o.item_id == "cult_mask" for o in get_interior("dh_attic").objects)
    party = PartyState()
    ok, _ = party.inventory.add("cult_mask")
    assert ok


def test_shop_goods_not_free_pickups():
    shop = get_interior("bildrath")
    for oid in ("shop_rope", "shop_torch", "shop_rations"):
        obj = next(o for o in shop.objects if o.id == oid)
        assert obj.kind == "prop"
        assert not obj.item_id


def test_cemetery_burial_with_coffin():
    from game import config
    from game.characters.builder import build_character
    from game.scenes.interior import InteriorScene
    from game.scenes.world import WorldScene

    sheet = build_character("human", "warrior", name="Hero")
    world = WorldScene(sheet=sheet)
    world.campaign.location_id = "village_barovia"
    world.party.quests.start("bury_kolyan", 1)
    world.party.quests.start("escort_ireena", 2)
    world.party.inventory.add("kolyan_coffin", 1)
    world.party.set_flag("carrying_kolyan")
    scene = InteriorScene(world, "cemetery")
    plot = next(o for o in scene.interior.objects if o.id == "grave_plot")
    ts = scene.interior.tile_size
    scene.player.x = plot.x * ts + ts / 2
    scene.player.y = plot.y * ts + ts / 2
    scene._examine()
    assert world.party.flag("kolyan_buried")
    assert world.party.quests.is_done("bury_kolyan")
    assert not world.party.inventory.has("kolyan_coffin")
    assert world.party.inventory.has("morninglord_symbol")


def test_house_wrath_triggers_from_attic():
    from game.characters.builder import build_character
    from game.scenes.interior import InteriorScene
    from game.scenes.world import WorldScene

    sheet = build_character("human", "warrior", name="Hero")
    world = WorldScene(sheet=sheet)
    world.party.set_flag("death_house_invited")
    world.party.set_flag("death_house_ritual_seen")
    scene = InteriorScene(world, "dh_attic")
    combat = scene._maybe_house_wrath_on_exit()
    assert combat is not None
