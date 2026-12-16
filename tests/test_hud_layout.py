"""Letterbox HUD anchors prefer empty gutters over the playfield."""

from game.gfx.hud_layout import centered_camera, compute_hud_anchors, map_screen_rect
from game.gfx.hud_panel import wrap_text
from game.gfx.fonts import get_font
import pygame

pygame.init()
pygame.display.set_mode((1, 1))


def test_death_house_letterbox_uses_right_gutter():
    # 28×18 tiles @ 32px → 896×576 inside 1280×720
    map_w, map_h = 28 * 32, 18 * 32
    cam_x, cam_y = centered_camera(map_w, map_h, map_w / 2, map_h / 2)
    assert cam_x == 0.0  # pinned left → wide right gutter for HUD
    left, top, right, bottom = map_screen_rect(map_w, map_h, cam_x, cam_y)
    assert left == 0
    assert right == map_w
    assert 1280 - right >= 180
    anchors = compute_hud_anchors(map_w, map_h, cam_x, cam_y)
    assert anchors.gutter == "right"
    assert anchors.info_x >= right
    assert anchors.info_x + 40 < 1280
    # Info column sits in the empty band, not over the map
    assert anchors.info_x >= anchors.map_right


def test_full_bleed_map_uses_overlay_column():
    map_w, map_h = 2000, 1500
    cam_x, cam_y = centered_camera(map_w, map_h, 400, 400)
    anchors = compute_hud_anchors(map_w, map_h, cam_x, cam_y)
    assert anchors.gutter == "overlay"
    assert anchors.info_x > 1280 // 2


def test_wrap_text_respects_width():
    font = get_font("consolas", 16)
    long = "WASD · E — войти/говорить · F — напасть · J — журнал/инвентарь · Esc — пауза"
    parts = wrap_text(font, long, 200)
    assert len(parts) >= 2
    assert all(font.size(p)[0] <= 200 + 8 for p in parts)


def test_text_panel_scrolls_instead_of_clipping():
    from game.gfx.hud_panel import blit_text_panel

    font = get_font("consolas", 16)
    surf = pygame.Surface((400, 400))
    long = (
        "Игрушки в пыли. Под половицей — правда: Роза и Торн давно мертвы. "
        "Они звали вас из-за порога смерти. Без этой правды ритуал внизу не откроется. "
        "Дальше — подвал: алтарь культа, затем круг у алтаря."
    )
    lines = [
        ("Дом Дёрстов — чердак", (230, 220, 200)),
        ("WASD · E осмотр · F бой · J журнал · Esc наружу", (140, 140, 140)),
        (f"E — осмотреть: Детский уголок", (180, 160, 120)),
        (long, (230, 210, 170)),
    ]
    tall = blit_text_panel(
        surf, font, lines, x=10, y=10, max_width=220, max_height=90, scroll_y=0
    )
    assert tall.scrolled is True
    assert tall.max_scroll > 0
    scrolled = blit_text_panel(
        surf, font, lines, x=10, y=10, max_width=220, max_height=90, scroll_y=tall.max_scroll
    )
    assert scrolled.scrolled is True
    assert scrolled.max_scroll == tall.max_scroll
