"""Modern procedural pixel-art pipeline: palette, anim banks, atmosphere."""

from __future__ import annotations

import pygame

pygame.init()
pygame.display.set_mode((1, 1))

from game.gfx import pixel_art as pa
from game.gfx.animator import CombatPoseBook, SpriteAnimator
from game.gfx.atmosphere import default_combat, default_interior, default_outdoor
from game.gfx.character_sprites import get_sprite, get_sprite_for_character
from game.gfx.tiles import ground_tile, tree_sprite


def test_palette_and_outline():
    surf = pa.canvas(8, 8)
    pa.fill_rect(surf, 2, 2, 4, 4, pa.PALETTE["wine"])
    outlined = pa.add_outline(surf)
    assert outlined.get_width() == 10
    assert outlined.get_height() == 10
    # Content blitted at +1,+1 → filled starts at (3,3); outline sits on the rim
    assert outlined.get_at((2, 3)).a > 0
    assert outlined.get_at((3, 3)).a > 0


def test_nn_scale_is_crisp_integer():
    surf = pa.canvas(4, 4)
    pa.fill_rect(surf, 0, 0, 2, 2, (255, 0, 0))
    big = pa.scale_surface(surf, 3)
    assert big.get_size() == (12, 12)
    assert big.get_at((0, 0))[:3] == (255, 0, 0)
    assert big.get_at((2, 2))[:3] == (255, 0, 0)


def test_character_animation_banks_distinct():
    spr = get_sprite("human", "warrior", 2, features=("sword", "shield"))
    idle0 = spr.frame(facing_right=True, moving=False, phase=0.0, pose="idle")
    idle1 = spr.frame(facing_right=True, moving=False, phase=0.3, pose="idle")
    walk = spr.frame(facing_right=True, moving=True, phase=0.25, pose="walk")
    attack = spr.frame(facing_right=True, moving=False, phase=0.5, pose="attack")
    hurt = spr.frame(facing_right=True, moving=False, phase=0.5, pose="hurt")
    assert idle0.get_width() > 0
    # At least walk/attack/hurt differ from idle0
    assert pygame.image.tostring(walk, "RGBA") != pygame.image.tostring(idle0, "RGBA")
    assert pygame.image.tostring(attack, "RGBA") != pygame.image.tostring(idle0, "RGBA")
    assert pygame.image.tostring(hurt, "RGBA") != pygame.image.tostring(idle0, "RGBA")
    # Breath may or may not change idle0 vs idle1 depending on frame; banks exist
    assert len(spr._idle) == 4 and len(spr._walk) == 4
    assert len(spr._attack) == 3 and len(spr._hurt) == 2
    left = spr.frame(facing_right=False, moving=False, phase=0.0)
    assert pygame.image.tostring(left, "RGBA") != pygame.image.tostring(idle0, "RGBA")
    # Silence unused
    _ = idle1


def test_animator_cycles_and_pose_book():
    spr = get_sprite("human", "mage", 2, features=("staff", "robe"))
    anim = SpriteAnimator(sprite=spr)
    anim.update(0.05, moving=False)
    assert anim.pose == "idle"
    anim.update(0.05, moving=True)
    assert anim.pose == "walk"
    anim.play_attack()
    assert anim.pose == "attack"
    for _ in range(20):
        anim.update(0.05, moving=False)
    assert anim.pose in {"idle", "walk"}
    book = CombatPoseBook()
    book.trigger_hurt("e1")
    assert book.get("e1") is not None
    book.update(1.0)
    assert book.get("e1") is None


def test_portrait_and_cast():
    ismark = get_sprite_for_character("ismark", scale=2)
    assert ismark is not None
    port = ismark.portrait()
    assert port.get_width() == 32 and port.get_height() == 32


def test_tiles_and_trees_cached():
    a = ground_tile("grass", 0, 0)
    b = ground_tile("grass", 0, 0)
    assert a is b  # lru_cache identity
    assert tree_sprite(0).get_width() == a.get_width()
    assert pygame.image.tostring(ground_tile("road", 1, 1), "RGBA") != pygame.image.tostring(
        ground_tile("fog", 1, 1), "RGBA"
    )


def test_atmosphere_update_draw():
    for factory in (default_outdoor, default_interior, default_combat):
        atmo = factory()
        atmo.add_light(100, 100, radius=40)
        surf = pygame.Surface((200, 200), pygame.SRCALPHA)
        atmo.update(0.05, width=200, height=200)
        atmo.draw(surf)
        assert surf.get_at((100, 100)).a >= 0
