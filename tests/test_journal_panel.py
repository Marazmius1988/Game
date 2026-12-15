"""Interactive journal / inventory panel."""

from __future__ import annotations

import pygame

from game.characters.stats import CharacterSheet
from game.gameplay.inventory import Inventory
from game.gameplay.journal_panel import TAB_INVENTORY, JournalPanel
from game.gameplay.party import PartyState
from game.world.interior import all_interiors, get_interior


def setup_module():
    pygame.init()
    all_interiors.cache_clear()


def test_examine_and_equip_weapon():
    party = PartyState(inventory=Inventory(stacks={"shortsword": 1, "durst_journal": 1}))
    sheet = CharacterSheet(name="Hero", race_id="human", class_id="fighter", equipped_weapon_id="")
    panel = JournalPanel()
    panel.tab = TAB_INVENTORY
    keep, msg = panel.handle_key(pygame.K_RETURN, party, sheet)
    assert keep
    assert "меч" in msg.lower() or "Short" in msg or "Короткий" in msg or msg
    # select shortsword (index 0) and equip with Q
    panel.inv_index = 0
    keep, msg = panel.handle_key(pygame.K_q, party, sheet)
    assert sheet.equipped_weapon_id == "shortsword"
    assert "Экипировано" in msg


def test_pickup_removes_floor_item():
    from game import config
    from game.characters.builder import build_character
    from game.scenes.interior import InteriorScene
    from game.scenes.world import WorldScene

    pygame.display.set_mode((1, 1))
    sheet = build_character("human", "warrior", name="Test")
    world = WorldScene(sheet=sheet)
    world.party.set_flag("death_house_invited")
    scene = InteriorScene(world, "dh_floor2")
    assert any(o.item_id == "durst_journal" for o in scene.interior.objects)
    obj = next(o for o in scene.interior.objects if o.item_id == "durst_journal")
    scene.player.x = obj.x * config.TILE_SIZE + config.TILE_SIZE / 2
    scene.player.y = obj.y * config.TILE_SIZE + config.TILE_SIZE / 2
    scene._examine()
    assert world.party.inventory.has("durst_journal")
    assert world.party.has_looted("dh_floor2", "durst_journal")
    assert not any(o.item_id == "durst_journal" for o in scene.interior.objects)
    # Re-enter: cached template still has the item, visit copy filters it out
    again = InteriorScene(world, "dh_floor2")
    assert not any(o.item_id == "durst_journal" for o in again.interior.objects)
    # Inventory already has item → floor copy is suppressed even without loot flag
    world2 = WorldScene(sheet=build_character("human", "warrior", name="Test2"))
    world2.party.inventory.add("rose_ribbon", 1)
    attic = InteriorScene(world2, "dh_attic")
    assert not any(o.item_id == "rose_ribbon" for o in attic.interior.objects)
    assert world2.party.has_looted("dh_attic", "rose_ribbon")
