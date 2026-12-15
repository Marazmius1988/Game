"""Side-view race models render without errors and differ by race."""

import pygame

from game.gfx.race_models import get_race_model


def setup_module():
    pygame.init()
    pygame.display.set_mode((1, 1))


def test_each_race_has_distinct_size_or_pixels():
    human = get_race_model("human", scale=2)
    tiefling = get_race_model("tiefling", scale=2)
    gnome = get_race_model("gnome", scale=2)

    h = human.frame(facing_right=True, moving=False, phase=0)
    t = tiefling.frame(facing_right=True, moving=False, phase=0)
    g = gnome.frame(facing_right=True, moving=False, phase=0)

    assert h.get_height() > g.get_height()
    assert t.get_width() >= h.get_width()
    # Pixel buffers should not be identical across races
    assert pygame.image.tostring(h, "RGBA") != pygame.image.tostring(t, "RGBA")
    assert pygame.image.tostring(h, "RGBA") != pygame.image.tostring(g, "RGBA")


def test_flip_facing_changes_pixels():
    model = get_race_model("human", scale=2)
    right = model.frame(facing_right=True, moving=False, phase=0)
    left = model.frame(facing_right=False, moving=False, phase=0)
    assert pygame.image.tostring(right, "RGBA") != pygame.image.tostring(left, "RGBA")
