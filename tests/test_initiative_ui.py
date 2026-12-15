"""Smoke tests for initiative tracker UI (dummy display)."""

from __future__ import annotations

import os

import pygame
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid
from combat_engine.loader import ENEMY_TEAM, PLAYER_TEAM
from combat_engine.models import Ability, Action, ActionType, Condition, DamageType, Entity, Stats
from ui_pygame.controller import CombatController
from ui_pygame.initiative_bar import InitiativeBar, short_name, tooltip_lines
from ui_pygame.renderer import CELL, GRID_ORIGIN, WINDOW_H, WINDOW_W, CombatRenderer


def _unit(name: str, team: str, pos: tuple[int, int], *, dex: int = 12) -> Entity:
    return Entity(
        name=name,
        team=team,
        max_hp=20,
        ac=14,
        stats=Stats(strength=14, dexterity=dex, constitution=12),
        proficiency_bonus=2,
        position=pos,
        actions=[
            Action(
                name="Strike",
                action_type=ActionType.ACTION,
                ability=Ability.STR,
                damage_formula="1d6+2",
                damage_type=DamageType.SLASHING,
            )
        ],
    )


@pytest.fixture
def surface():
    # Off-screen surface — avoids fighting other suites for display size.
    pygame.init()
    return pygame.Surface((WINDOW_W, WINDOW_H))


def test_short_name_and_tooltip():
    ent = _unit("ДлинноеИмяГероя", PLAYER_TEAM, (1, 1))
    assert "…" in short_name(ent.name, 9)
    lines = tooltip_lines(ent)
    assert ent.name in lines[0]
    assert "HP" in lines[1]
    assert "Состояния" in lines[2]


def test_initiative_bar_hit_test_and_draw(surface):
    hero = _unit("Hero", PLAYER_TEAM, (1, 1), dex=16)
    foe = _unit("Goblin", ENEMY_TEAM, (4, 4), dex=10)
    hero.add_condition(Condition.POISONED, 2)
    engine = CombatEngine([hero, foe], grid=BattleGrid(8, 8), rng_seed=3)
    engine.start()
    engine.initiative_order = [hero, foe]
    engine.turn_index = 0
    engine.round_number = 2

    bar = InitiativeBar()
    bar.draw(surface, engine, hover_entity_id=hero.id)
    assert len(bar.card_rects) >= 2
    rect, eid = bar.card_rects[0]
    assert eid == hero.id
    assert bar.hit_test(rect.centerx, rect.centery) == hero.id
    assert bar.hit_test(0, 0) is None


def test_renderer_layout_clears_hud():
    """10×10 grid below initiative strip must not overlap the HUD band."""
    assert GRID_ORIGIN[1] + 10 * CELL <= 600


def test_controller_hover_sync_and_draw(surface):
    hero = _unit("Hero", PLAYER_TEAM, (2, 2), dex=14)
    foe = _unit("Orc", ENEMY_TEAM, (5, 5), dex=10)
    grid = BattleGrid(8, 8)
    engine = CombatEngine([hero, foe], grid=grid, rng_seed=5)
    engine.start()
    ctrl = CombatController(engine=engine, grid=grid, entities=[hero, foe])
    ctrl.draw(surface)

    assert ctrl.renderer.initiative_bar.card_rects
    rect, eid = ctrl.renderer.initiative_bar.card_rects[0]
    event = pygame.event.Event(pygame.MOUSEMOTION, {"pos": rect.center})
    assert ctrl.handle_event(event) is True
    assert ctrl.hover_entity_id == eid
    ctrl.draw(surface)


def test_condition_badges_draw(surface):
    hero = _unit("Hero", PLAYER_TEAM, (1, 1))
    foe = _unit("Bug", ENEMY_TEAM, (3, 3))
    hero.add_condition(Condition.PRONE, 1)
    hero.add_condition(Condition.STUNNED, 1)
    engine = CombatEngine([hero, foe], grid=BattleGrid(6, 6), rng_seed=1)
    engine.start()
    renderer = CombatRenderer()
    renderer.draw(
        surface,
        engine=engine,
        grid=engine.grid,
        entities=[hero, foe],
        log_lines=[],
        selected_action_index=0,
        hover=None,
        reachable=set(),
        path_preview=[],
        aim_enemy=None,
        end_turn_rect=pygame.Rect(0, 0, 0, 0),
        action_rects=[],
        hover_entity_id=hero.id,
        mouse_pos=(100, 100),
    )
