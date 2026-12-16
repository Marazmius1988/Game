"""Death House prologue: full exploration gates, floors, escape."""

import pygame

from game.campaign.loader import load_campaign
from game.gameplay.death_house_progress import (
    can_complete_ritual,
    missing_ritual_flags,
)
from game.gameplay.dialogue import choose, start_dialogue
from game.gameplay.items_catalog import load_items
from game.gameplay.party import PartyState
from game.world.interior import all_interiors, get_interior, has_interior
from game.world.map import TileMap


def setup_module():
    pygame.init()
    pygame.display.set_mode((1, 1))
    load_campaign.cache_clear()
    all_interiors.cache_clear()
    load_items.cache_clear()


def _pick(view, text_substr: str, party: PartyState):
    for i, ch in enumerate(view.choices):
        if text_substr.lower() in ch.text.lower():
            return choose(view, i, party)
    raise AssertionError(f"no choice {text_substr!r} in {[c.text for c in view.choices]}")


def test_death_house_map_and_npcs():
    m = TileMap.load("death_house")
    assert m.width == 28
    assert any(b.id == "death_house_manor" for b in m.buildings)
    assert {n.id for n in m.npcs} >= {"rose", "thorn"}
    assert m.blocks(0, 0) is True


def test_death_house_floors_linked():
    assert has_interior("dh_floor1")
    assert has_interior("dh_floor2")
    assert has_interior("dh_attic")
    assert has_interior("dh_basement")
    f1 = get_interior("dh_floor1")
    portals = {o.portal_to for o in f1.objects if o.portal_to}
    assert "dh_floor2" in portals
    assert "dh_basement" in portals
    basement = get_interior("dh_basement")
    assert any(o.id == "dh_ritual" for o in basement.objects)
    assert any(o.id == "cult_altar" for o in basement.objects)
    assert any(o.item_id == "durst_journal" for o in get_interior("dh_floor2").objects)
    assert any(o.item_id == "rose_ribbon" for o in get_interior("dh_attic").objects)
    # Expanded rooms present
    assert any(o.id == "dh_kitchen" for o in f1.objects)
    assert any(o.id == "dh_portrait" for o in f1.objects)
    # Chairs sit next to the hearth; cult props cluster around the circle
    hearth = next(o for o in f1.objects if o.id == "dh_hearth")
    chairs = next(o for o in f1.objects if o.id == "dh_den")
    assert abs(hearth.x - chairs.x) + abs(hearth.y - chairs.y) <= 2
    altar = next(o for o in basement.objects if o.id == "cult_altar")
    ritual = next(o for o in basement.objects if o.id == "dh_ritual")
    chains = next(o for o in basement.objects if o.id == "cult_chains")
    assert abs(altar.x - ritual.x) + abs(altar.y - ritual.y) <= 2
    assert abs(chains.x - ritual.x) + abs(chains.y - ritual.y) <= 3


def test_rose_quest_and_unique_items():
    party = PartyState()
    v = start_dialogue("rose", party)
    v = _pick(v, "войдём", party)
    assert party.quests.is_active("death_house")
    assert party.flag("death_house_invited")

    ok, _ = party.inventory.add("durst_journal")
    assert ok
    ok2, msg = party.inventory.add("durst_journal")
    assert not ok2
    assert "повторно" in msg

    ok, _ = party.inventory.add("rose_ribbon")
    assert ok
    assert not party.inventory.add("rose_ribbon")[0]


def test_ritual_blocked_without_full_exploration():
    party = PartyState()
    v = start_dialogue("rose", party)
    _pick(v, "войдём", party)

    v = start_dialogue("dh_ritual", party)
    texts = [c.text for c in v.choices]
    assert any("Попытаться" in t for t in texts)
    assert not any(t.startswith("Склониться") for t in texts)
    assert missing_ritual_flags(party) == [
        "read_durst_journal",
        "found_children_truth",
        "examined_cult_altar",
    ]

    v = _pick(v, "Попытаться", party)
    assert "дневника" in v.text.lower() or "чердак" in v.text.lower() or "алтар" in v.text.lower()
    assert not party.flag("death_house_ritual_seen")


def test_full_path_ritual_then_escape_to_village():
    party = PartyState()
    v = start_dialogue("rose", party)
    v = _pick(v, "войдём", party)

    party.set_flag("read_durst_journal")
    party.set_flag("found_children_truth")
    party.set_flag("examined_cult_altar")
    assert can_complete_ritual(party)

    v = start_dialogue("dh_ritual", party)
    v = _pick(v, "Склониться", party)
    assert party.flag("death_house_ritual_seen")
    assert party.quests.active.get("death_house") == 5

    v = start_dialogue("rose", party)
    v = _pick(v, "правду", party)
    assert party.quests.is_done("death_house")
    assert v.travel_to == "village_barovia" or party.flag("death_house_escaped")
    if not v.ended:
        v = _pick(v, "Прощайте", party)
    assert v.travel_to == "village_barovia"
    assert party.flag("death_house_escaped")


def test_nursemaid_rest_after_attic_truth():
    party = PartyState()
    party.set_flag("found_children_truth")
    v = start_dialogue("nursemaid", party)
    assert any("правду о детях" in c.text.lower() for c in v.choices)
    v = _pick(v, "правду о детях", party)
    assert party.flag("nursemaid_laid_rest")
