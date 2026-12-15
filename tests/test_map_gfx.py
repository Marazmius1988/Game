"""Textured tiles and named building sprites."""

import pygame

from game.gfx.buildings import building_surface
from game.gfx.tiles import ground_tile, tree_sprite


def setup_module():
    pygame.init()
    pygame.display.set_mode((1, 1))


def test_ground_textures_differ():
    road = ground_tile("road", 0, 0)
    grass = ground_tile("grass", 0, 0)
    fog = ground_tile("fog", 0, 0)
    assert pygame.image.tostring(road, "RGBA") != pygame.image.tostring(grass, "RGBA")
    assert pygame.image.tostring(grass, "RGBA") != pygame.image.tostring(fog, "RGBA")


def test_building_types_are_distinct():
    tavern = building_surface("tavern", 5, 4)
    church = building_surface("church", 5, 5)
    mansion = building_surface("mansion", 6, 4)
    cemetery = building_surface("cemetery", 5, 4)
    shop = building_surface("shop", 4, 3)
    mary = building_surface("mad_mary", 4, 3)
    zombie = building_surface("zombie_house", 3, 3)
    assert tavern.get_width() > 0 and church.get_height() > 0
    assert pygame.image.tostring(tavern, "RGBA") != pygame.image.tostring(church, "RGBA")
    assert pygame.image.tostring(mansion, "RGBA") != pygame.image.tostring(cemetery, "RGBA")
    assert pygame.image.tostring(shop, "RGBA") != pygame.image.tostring(mary, "RGBA")
    assert pygame.image.tostring(zombie, "RGBA") != pygame.image.tostring(shop, "RGBA")
    assert tree_sprite(0).get_width() == ground_tile("grass", 1, 1).get_width()
