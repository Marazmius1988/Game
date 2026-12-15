"""Party journal polish: heal/dismiss companions + Barovia event flags in saves."""

from __future__ import annotations

import random

import pygame

from game.campaign.state import CampaignState
from game.characters.stats import AbilityScores, CharacterSheet
from game.gameplay import savegame
from game.gameplay.dialogue import choose, start_dialogue
from game.gameplay.journal_panel import TAB_INVENTORY, TAB_PARTY, TAB_QUESTS, JournalPanel
from game.gameplay.party import PartyState


def _companion(name: str = "Исмарк", *, hp: int = 10, max_hp: int = 20) -> CharacterSheet:
    return CharacterSheet(
        name=name,
        companion_id=name.lower(),
        race_name="Человек",
        class_name="Воин",
        race_id="human",
        class_id="warrior",
        level=1,
        hp=hp,
        max_hp=max_hp,
        armor_class=14,
        abilities=AbilityScores(str=16, dex=12, con=14, int=10, wis=11, cha=10),
        equipped_weapon_id="shortsword",
    )


def test_heal_companion_with_potion():
    party = PartyState()
    party.inventory.add("potion_healing", 2)
    ally = _companion(hp=5, max_hp=20)
    party.add_companion(ally)
    ok, msg = party.use_healing_potion_on(ally, rng=random.Random(1))
    assert ok
    assert ally.hp > 5
    assert ally.hp <= 20
    assert party.inventory.count("potion_healing") == 1
    assert "HP" in msg


def test_heal_refuses_full_hp_and_missing_potion():
    party = PartyState()
    ally = _companion(hp=20, max_hp=20)
    party.add_companion(ally)
    ok, msg = party.use_healing_potion_on(ally)
    assert not ok
    assert "здравии" in msg.lower() or "полн" in msg.lower()

    ally.hp = 10
    ok, msg = party.use_healing_potion_on(ally)
    assert not ok
    assert "нет" in msg.lower()


def test_dismiss_companion():
    party = PartyState()
    ally = _companion("Ирина")
    party.add_companion(ally)
    assert party.has_companion("ирина")
    ok, msg = party.remove_companion("ирина")
    assert ok
    assert not party.has_companion("ирина")
    assert "покидает" in msg.lower() or "отряд" in msg.lower()


def test_journal_tabs_and_party_heal_dismiss():
    pygame.init()
    party = PartyState()
    party.inventory.add("potion_healing", 1)
    party.inventory.add("shortsword", 1)
    lead = CharacterSheet(name="Герой", race_name="Человек", class_name="Воин")
    ally = _companion("Исмарк", hp=4, max_hp=20)
    party.add_companion(ally)
    panel = JournalPanel()
    assert panel.tab == TAB_QUESTS
    panel.handle_key(pygame.K_TAB, party, lead)
    assert panel.tab == TAB_INVENTORY
    panel.handle_key(pygame.K_TAB, party, lead)
    assert panel.tab == TAB_PARTY

    panel.party_index = 1  # companion
    keep, msg = panel.handle_key(pygame.K_h, party, lead)
    assert keep
    assert ally.hp > 4
    assert party.inventory.count("potion_healing") == 0

    # Dismiss with confirmation
    panel.party_index = 1
    keep, msg = panel.handle_key(pygame.K_d, party, lead)
    assert "подтверд" in msg.lower() or "Отпустить" in msg
    keep, msg = panel.handle_key(pygame.K_d, party, lead)
    assert not party.has_companion("исмарк")


def test_barovia_doru_flags_and_party_persist_in_save(tmp_path, monkeypatch):
    monkeypatch.setattr(savegame.config, "SAVES_DIR", tmp_path)
    party = PartyState()
    party.set_flag("doru_defeated")
    party.set_flag("doru_met")
    party.quests.start("church_doru", 2)
    party.quests.complete("church_doru")
    party.road_steps = 9
    party.encounter_cooldown = 15
    ally = _companion("Исмарк", hp=12, max_hp=20)
    party.add_companion(ally)
    party.inventory.add("potion_healing", 3)
    sheet = CharacterSheet(name="Герой", race_name="Человек", class_name="Воин", hp=18, max_hp=20)
    camp = CampaignState.new_game()
    savegame.save_game(
        2,
        campaign=camp,
        party=party,
        sheet=sheet,
        player_x=10.0,
        player_y=20.0,
        map_id="village_barovia",
    )
    data = savegame.load_game(2)
    assert data is not None
    loaded = data["party"]
    assert loaded.flag("doru_defeated")
    assert loaded.quests.is_done("church_doru")
    assert loaded.road_steps == 9
    assert loaded.encounter_cooldown == 15
    assert loaded.has_companion("исмарк")
    assert loaded.companions[0].hp == 12
    assert loaded.inventory.count("potion_healing") == 3


def test_doru_lock_dialogue_still_works_after_merge():
    party = PartyState()
    sheet = CharacterSheet(
        name="Герой",
        abilities=AbilityScores(str=10, dex=10, con=10, int=10, wis=10, cha=18),
    )
    view = start_dialogue("doru", party)
    assert view is not None

    class _Rng:
        def randint(self, a, b):
            return 15

    for i, ch in enumerate(view.choices):
        if "Успокоить" in ch.text:
            view = choose(view, i, party, sheet=sheet, rng=_Rng())
            break
    else:
        raise AssertionError("lock choice missing")
    assert party.flag("doru_locked")
    assert party.quests.is_done("church_doru")
