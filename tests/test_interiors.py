"""Interior layouts, story objects, enter/exit helpers."""

import pygame

from game.world.interior import all_interiors, get_interior, has_interior
from game.world.map import TileMap


def setup_module():
    pygame.init()
    pygame.display.set_mode((1, 1))


def test_all_story_and_zombie_interiors_exist():
    ids = set(all_interiors())
    needed = {
        "bildrath",
        "blood_of_vine",
        "mad_mary",
        "burgomaster",
        "church",
        "cemetery",
        "zombie_house_w",
        "zombie_house_n",
        "zombie_house_e",
    }
    assert needed <= ids


def test_interiors_have_unique_styles_and_exits():
    styles = {}
    for iid, interior in all_interiors().items():
        has_door = any(2 in row for row in interior.tiles)
        has_portal = any(o.portal_to for o in interior.objects)
        assert has_door or has_portal, f"no exit door/portal in {iid}"
        styles[iid] = interior.style
        # spawn not in wall
        sx, sy = interior.spawn
        assert not interior.blocks(sx, sy)
    assert styles["blood_of_vine"] == "tavern"
    assert styles["church"] == "church"
    assert styles["bildrath"] == "shop"
    assert styles["dh_floor1"] == "death_house"
    story = ("bildrath", "blood_of_vine", "mad_mary", "burgomaster", "church", "cemetery")
    assert len({styles[i] for i in story}) == 6


def test_story_items_present():
    mary = get_interior("mad_mary")
    # Doll is a prop (Mary grants unique via dialogue — not free floor loot)
    assert any(o.id == "blinsky_doll" and o.kind == "prop" for o in mary.objects)
    mansion = get_interior("burgomaster")
    assert any(o.item_id == "kolyan_coffin" for o in mansion.objects)
    assert any(o.id == "symbol_1" and o.kind == "prop" for o in mansion.objects)
    church = get_interior("church")
    assert any(o.id == "hatch" and o.kind == "portal" and o.portal_to == "church_basement" for o in church.objects)
    basement = get_interior("church_basement")
    assert any(o.id == "doru" and o.kind == "npc" for o in basement.objects)
    shop = get_interior("bildrath")
    assert any(o.id == "shop_rope" and o.kind == "prop" for o in shop.objects)
    tavern = get_interior("blood_of_vine")
    assert any(o.id == "ismark" for o in tavern.objects)


def test_buildings_link_to_interiors():
    tilemap = TileMap.load("village_barovia")
    for b in tilemap.buildings:
        assert has_interior(b.interior_id or b.id)


def test_bake_interior():
    interior = get_interior("blood_of_vine")
    baked = interior.ensure_baked()
    assert baked.get_width() == interior.width * interior.tile_size
    assert baked.get_height() == interior.height * interior.tile_size
    assert interior.tile_size >= 32


def test_interior_tile_size_fills_window():
    from game import config

    tavern = get_interior("blood_of_vine")
    # Small rooms must upscale so they are not a corner postage stamp.
    assert tavern.tile_size > config.TILE_SIZE
    map_w, map_h = tavern.pixel_size()
    assert map_w >= config.WINDOW_WIDTH * 0.55
    assert map_h >= config.WINDOW_HEIGHT * 0.55
