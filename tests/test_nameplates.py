"""Nameplates de-overlap when anchors are close (Rose / Thorn case)."""

import pygame

pygame.init()
pygame.display.set_mode((1, 1))

from game.gfx.nameplates import Nameplate, layout_nameplates
from game.world.map import TileMap


def test_close_nameplates_do_not_overlap():
    plates = [
        Nameplate("Роза", 100, 80),
        Nameplate("Торн", 116, 80),
    ]
    laid = layout_nameplates(plates)
    assert len(laid) == 2
    _, a = laid[0]
    _, b = laid[1]
    assert not a.colliderect(b)


def test_death_house_npc_offsets_spread_siblings():
    tilemap = TileMap.load("death_house")
    offsets = tilemap._npc_visual_offsets()
    assert "rose" in offsets and "thorn" in offsets
    assert offsets["rose"] != offsets["thorn"]
    # Horizontal separation
    assert abs(offsets["rose"][0] - offsets["thorn"][0]) >= 8
