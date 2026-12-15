"""Save / load slots."""

from game.campaign.state import CampaignState
from game.characters.stats import CharacterSheet
from game.gameplay import savegame
from game.gameplay.party import PartyState


def test_save_and_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(savegame.config, "SAVES_DIR", tmp_path)
    party = PartyState()
    party.set_flag("death_house_invited")
    party.quests.start("death_house", 1)
    sheet = CharacterSheet(name="Test", race_name="Человек", class_name="Воин")
    camp = CampaignState.new_game()
    msg = savegame.save_game(
        1,
        campaign=camp,
        party=party,
        sheet=sheet,
        player_x=100.0,
        player_y=200.0,
        map_id="death_house",
    )
    assert "Сохранено" in msg
    slots = savegame.list_slots()
    assert not slots[0]["empty"]
    data = savegame.load_game(1)
    assert data is not None
    assert data["party"].flag("death_house_invited")
    assert data["party"].quests.is_active("death_house")
    assert data["player_x"] == 100.0
    assert data["sheet"].name == "Test"
