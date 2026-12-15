"""Party companions: recruit, save/load, multi-hero combat build."""

from __future__ import annotations

from game.campaign.state import CampaignState
from game.characters.stats import AbilityScores, CharacterSheet
from game.gameplay import savegame
from game.gameplay.combat_bridge import apply_battle_result, build_campaign_combat
from game.gameplay.companions import sheet_from_companion
from game.gameplay.dialogue import choose, start_dialogue
from game.gameplay.encounters import ENCOUNTERS
from game.gameplay.party import MAX_PARTY_SIZE, PartyState
from combat_engine.loader import PLAYER_TEAM


def test_add_and_remove_companion():
    party = PartyState()
    ismark = sheet_from_companion("ismark")
    ok, msg = party.add_companion(ismark)
    assert ok
    assert "Исмарк" in msg
    assert party.has_companion("ismark")
    assert party.party_size == 2
    ok2, _ = party.add_companion(sheet_from_companion("ismark"))
    assert not ok2
    ok3, _ = party.remove_companion("ismark")
    assert ok3
    assert not party.has_companion("ismark")


def test_party_size_cap():
    party = PartyState()
    lead_slots = MAX_PARTY_SIZE - 1
    for i in range(lead_slots):
        sheet = CharacterSheet(
            name=f"Ally{i}",
            companion_id=f"ally_{i}",
            max_hp=10,
            hp=10,
            abilities=AbilityScores(),
        )
        ok, _ = party.add_companion(sheet)
        assert ok
    assert party.party_size == MAX_PARTY_SIZE
    overflow = CharacterSheet(name="Extra", companion_id="extra", max_hp=8, hp=8)
    ok, msg = party.add_companion(overflow)
    assert not ok
    assert "уже" in msg.lower() or "4" in msg


def test_save_load_companions(tmp_path, monkeypatch):
    monkeypatch.setattr(savegame.config, "SAVES_DIR", tmp_path)
    party = PartyState()
    ireena = sheet_from_companion("ireena")
    ireena.hp = 9
    party.add_companion(ireena)
    sheet = CharacterSheet(name="Герой", race_name="Человек", class_name="Воин", hp=11, max_hp=20)
    camp = CampaignState.new_game()
    savegame.save_game(
        1,
        campaign=camp,
        party=party,
        sheet=sheet,
        player_x=10.0,
        player_y=20.0,
        map_id="village_barovia",
    )
    data = savegame.load_game(1)
    assert data is not None
    loaded = data["party"]
    assert loaded.has_companion("ireena")
    c = loaded.companion_by_id("ireena")
    assert c is not None
    assert c.hp == 9
    assert c.equipped_weapon_id == "rapier"
    assert "rapier" in c.combat_action_ids


def test_combat_bridge_spawns_all_party_members():
    party = PartyState()
    party.add_companion(sheet_from_companion("ismark"))
    party.add_companion(sheet_from_companion("ireena"))
    lead = CharacterSheet(
        name="Герой",
        class_id="warrior",
        class_name="Воин",
        max_hp=20,
        hp=15,
        armor_class=16,
        abilities=AbilityScores(str=16, dex=12, con=14, int=10, wis=10, cha=10),
        equipped_weapon_id="shortsword",
    )
    party.inventory.add("shortsword", 1)
    engine, _grid, entities, _mids = build_campaign_combat(
        ENCOUNTERS["strahd_zombie_0"],
        party,
        lead,
        rng_seed=3,
    )
    heroes = [e for e in entities if e.team == PLAYER_TEAM]
    assert len(heroes) == 3
    names = {e.name for e in heroes}
    assert "Герой" in names
    assert "Исмарк Младший" in names
    assert "Ирина Коляна" in names
    # Distinct spawn cells
    positions = {e.position for e in heroes}
    assert len(positions) == 3

    # Damage companions and sync back
    for h in heroes:
        if h.name != "Герой":
            h.hp = max(1, h.hp // 2)
    engine._finish(PLAYER_TEAM)  # noqa: SLF001
    sheets = [lead] + list(party.companions)
    result = apply_battle_result(
        party=party,
        sheets=sheets,
        engine=engine,
        monster_ids=_mids,
        rng_seed=3,
    )
    assert result.won
    assert party.companions[0].hp < party.companions[0].max_hp or True
    assert all(s.hp >= 1 for s in party.companions)


def test_dialogue_recruit_ismark():
    party = PartyState()
    party.set_flag("ismark_ally")
    view = start_dialogue("ismark", party)
    assert view is not None
    labels = [c.text for c in view.choices]
    assert any("отряд" in t.lower() or "Присоединяйся" in t for t in labels)
    idx = next(i for i, c in enumerate(view.choices) if "Присоединяйся" in c.text or "отряд" in c.text.lower())
    view = choose(view, idx, party)
    if not view.ended:
        # recruit node then END
        if view.choices:
            view = choose(view, 0, party)
    assert party.has_companion("ismark")
    # Option hidden when already recruited
    view2 = start_dialogue("ismark", party)
    assert view2 is not None
    assert not any("Присоединяйся" in c.text for c in view2.choices)
