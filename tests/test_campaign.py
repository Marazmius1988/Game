"""Campaign / map loading for Curse of Strahd adaptation."""

from game.campaign import CampaignState, get_location, load_campaign
from game.world.map import TileMap, SOLID_TILES


def test_campaign_start_is_village_barovia():
    camp = load_campaign()
    assert camp.id == "curse_of_strahd"
    assert camp.start_location_id == "village_barovia"
    assert camp.start_hook_id == "creeping_mist"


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
