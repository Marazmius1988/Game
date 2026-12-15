"""Campaign / map loading for Curse of Strahd adaptation."""

from game.campaign import CampaignState, get_location, load_campaign
from game.campaign.intro import build_intro_pages
from game.world.interior import all_interiors
from game.world.map import TileMap, SOLID_TILES


def setup_module():
    load_campaign.cache_clear()
    all_interiors.cache_clear()


def test_campaign_start_is_death_house_prologue():
    camp = load_campaign()
    assert camp.id == "curse_of_strahd"
    assert camp.start_location_id == "death_house"
    assert camp.start_hook_id == "creeping_mist"
    assert camp.use_prologue is True


def test_intro_pages_are_diegetic_for_start_hook():
    camp = load_campaign()
    pages = build_intro_pages(camp)
    assert len(pages) >= 3
    joined = " ".join((p.gm or " ".join(p.lines)) for p in pages)
    assert "Баровия" in joined
    assert "туман" in joined.lower() or "Туман" in joined
    assert "дом" in joined.lower() or "Дети" in " ".join(p.title for p in pages)
    # unused hooks / meta / rules stay out of player prose
    assert "письмо" not in joined.lower()
    assert "Вистани" not in joined
    assert "уровн" not in joined.lower()
    assert "WASD" not in joined
    assert "прототип" not in joined.lower()
    assert "управлени" not in joined.lower()


def test_game_master_narrator_beats():
    from game.gameplay.narrator import gm_enabled, gm_name, load_gm, refresh_narrator
    from game.gameplay.party import PartyState

    load_gm.cache_clear()
    assert gm_enabled()
    assert gm_name() == "Мастер"
    party = PartyState()
    line = refresh_narrator(party, location_id="death_house")
    assert "дом" in line.lower() or "троп" in line.lower()
    assert "dh_grounds" in party.narrator.seen_beats
    party.set_flag("death_house_invited")
    line2 = refresh_narrator(party, location_id="death_house")
    assert line2
    assert "dh_invited" in party.narrator.seen_beats


def test_death_house_location_has_map():
    loc = get_location("death_house")
    assert loc.map_id == "death_house"


def test_location_level_bands():
    village = get_location("village_barovia")
    assert village.level_band == (1, 3)
    castle = get_location("castle_ravenloft")
    assert castle.level_band[0] >= 9


def test_campaign_state_summary():
    state = CampaignState.new_game()
    assert "Баровия" in state.summary_line() or "Проклятье" in state.summary_line()


def test_village_map_loads_and_blocks_fog():
    tilemap = TileMap.load("village_barovia")
    assert tilemap.width == 40
    assert tilemap.height == 22
    assert 3 in SOLID_TILES
    assert tilemap.blocks(0, 0) is True  # fog edge
    sx, sy = tilemap.player_spawn_pixels()
    assert sx > 0 and sy > 0


def test_village_named_buildings():
    tilemap = TileMap.load("village_barovia")
    types = {b.type for b in tilemap.buildings}
    assert {"tavern", "church", "mansion", "cemetery", "shop", "mad_mary", "zombie_house"} <= types
    areas = {b.chapter_area for b in tilemap.buildings if b.chapter_area}
    assert areas == {"E1", "E2", "E3", "E4", "E5", "E6"}
    tavern = next(b for b in tilemap.buildings if b.id == "blood_of_vine")
    assert "лозы" in tavern.name.lower() or "виноград" in tavern.name.lower()
    assert tilemap.blocks(tavern.x + 1, tavern.y + 1) is True
    cemetery = next(b for b in tilemap.buildings if b.type == "cemetery")
    assert tilemap.blocks(cemetery.x + 1, cemetery.y + 1) is False
    zombies = [b for b in tilemap.buildings if "strahd_zombie" in b.tags]
    assert len(zombies) >= 2
    assert all(b.interactive for b in zombies)
