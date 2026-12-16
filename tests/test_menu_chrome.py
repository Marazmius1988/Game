"""Start-menu backdrop and gold outlined text."""

from pathlib import Path

import pygame

pygame.init()
pygame.display.set_mode((1, 1))

from game import config
from game.gfx.fonts import get_font
from game.gfx.menu_chrome import blit_menu_backdrop, render_outlined_text
from game.scenes.boot import BootScene
from game.scenes.character_create import CharacterCreateScene
from game.scenes.intro import IntroScene


def test_menu_backdrop_asset_exists():
    assert (config.ASSETS_DIR / "menu_backdrop.jpg").is_file()


def test_backdrop_fills_surface():
    surf = pygame.Surface((320, 180))
    surf.fill((255, 0, 255))
    blit_menu_backdrop(surf)
    # Should no longer be solid magenta
    assert surf.get_at((10, 10)) != (255, 0, 255, 255)


def test_gold_outline_text_larger_than_plain():
    font = get_font("consolas", 20)
    plain = font.render("Тест", True, (212, 175, 55))
    outlined = render_outlined_text(font, "Тест", outline_width=2)
    assert outlined.get_width() > plain.get_width()
    assert outlined.get_height() > plain.get_height()


def test_boot_scene_draws_without_error():
    scene = BootScene()
    surf = pygame.Surface((640, 360))
    scene.draw(surf)
    scene.mode = "controls"
    scene._rebuild_items()
    scene.draw(surf)
    scene.mode = "load"
    scene._rebuild_items()
    scene.draw(surf)


def test_boot_root_has_no_glavnoe_menu_label():
    scene = BootScene()
    assert scene.mode == "root"
    # Section titles only for submenus
    assert "Главное меню" not in scene.items


def test_intro_and_create_draw_on_backdrop():
    surf = pygame.Surface((640, 360))
    surf.fill((255, 0, 255))
    IntroScene().draw(surf)
    assert surf.get_at((10, 10)) != (255, 0, 255, 255)
    surf.fill((255, 0, 255))
    CharacterCreateScene().draw(surf)
    assert surf.get_at((10, 10)) != (255, 0, 255, 255)
