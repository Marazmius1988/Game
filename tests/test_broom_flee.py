"""Death House broom: reachable melee map + embedded flee."""

from __future__ import annotations

import os
from collections import deque

import pygame
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from combat_engine.grid import BattleGrid
from combat_engine.loader import ENEMY_TEAM, PLAYER_TEAM, ContentLibrary, grid_from_map
from game.characters.stats import AbilityScores, CharacterSheet
from game.gameplay.combat_bridge import build_campaign_combat
from game.gameplay.encounters import ENCOUNTERS
from game.gameplay.party import PartyState
from game.scenes.combat_scene import CombatScene
from game.scenes.world import WorldScene
from ui_pygame.controller import CombatController


def _bfs_reachable(grid: BattleGrid, start: tuple[int, int]) -> set[tuple[int, int]]:
    seen = {start}
    q: deque[tuple[int, int]] = deque([start])
    while q:
        x, y = q.popleft()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nxt = (x + dx, y + dy)
                if nxt in seen:
                    continue
                if grid.is_walkable(nxt):
                    seen.add(nxt)
                    q.append(nxt)
    return seen


def test_broom_closet_map_connects_hero_and_enemy():
    lib = ContentLibrary()
    assert "broom_closet" in lib.maps
    data = lib.maps["broom_closet"]
    grid = grid_from_map(data)
    hero = tuple(data["hero_spawns"][0])
    enemy = tuple(data["enemy_spawns"][0])
    reach = _bfs_reachable(grid, hero)
    # Occupied enemy cell itself may be non-walkable; adjacency is enough for melee.
    ex, ey = enemy
    assert any(
        (ex + dx, ey + dy) in reach
        for dx in (-1, 0, 1)
        for dy in (-1, 0, 1)
        if not (dx == 0 and dy == 0)
        and 0 <= ex + dx < grid.width
        and 0 <= ey + dy < grid.height
    )


def test_broom_hazard_uses_closet_not_bridge():
    spec = ENCOUNTERS["broom_hazard"]
    assert spec.map_id == "broom_closet"


def test_melee_warrior_can_close_to_broom():
    sheet = CharacterSheet(
        name="Воин",
        class_id="warrior",
        max_hp=14,
        hp=14,
        armor_class=14,
        abilities=AbilityScores(str=16, dex=12, con=14, int=10, wis=10, cha=10),
    )
    party = PartyState()
    engine, grid, entities, _ = build_campaign_combat(
        ENCOUNTERS["broom_hazard"], party, sheet, rng_seed=3
    )
    engine.start()
    hero = next(e for e in entities if e.team == PLAYER_TEAM)
    broom = next(e for e in entities if e.team == ENEMY_TEAM)
    reach: set[tuple[int, int]] = set()
    start = hero.position
    seen = {start}
    q: deque[tuple[int, int]] = deque([start])
    while q:
        x, y = q.popleft()
        reach.add((x, y))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nxt = (x + dx, y + dy)
                if nxt in seen:
                    continue
                if grid.is_walkable(nxt, ignore_id=hero.id):
                    seen.add(nxt)
                    q.append(nxt)
    bx, by = broom.position
    assert any(
        (bx + dx, by + dy) in reach
        for dx in (-1, 0, 1)
        for dy in (-1, 0, 1)
        if not (dx == 0 and dy == 0)
    )


@pytest.fixture
def surface():
    pygame.init()
    pygame.display.set_mode((1, 1))
    return pygame.Surface((1280, 720))


def test_embedded_flee_aborts_without_clear_flag(surface):
    sheet = CharacterSheet(name="Герой", class_id="warrior", max_hp=12, hp=12, armor_class=14)
    world = WorldScene(sheet)
    scene = CombatScene(world, ENCOUNTERS["broom_hazard"], rng_seed=4)
    assert not world.party.flag("cleared_broom_hazard")
    assert not scene.ctrl.engine.is_finished
    scene.ctrl.dismiss_briefing()

    # First Esc only arms flee
    esc = pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_ESCAPE})
    scene.ctrl.handle_event(esc)
    assert not scene.ctrl.engine.is_finished
    assert scene.ctrl._flee_armed  # noqa: SLF001

    # Second Esc flees
    scene.ctrl.handle_event(esc)
    assert scene.ctrl.fled
    assert scene.ctrl.engine.is_finished
    assert scene.ctrl.request_return

    nxt = scene.update(0.016)
    assert nxt is world
    assert not world.party.flag("cleared_broom_hazard")


def test_flee_button_confirms_immediately(surface):
    sheet = CharacterSheet(name="Герой", class_id="barbarian", max_hp=16, hp=16, armor_class=13)
    party = PartyState()
    engine, grid, entities, _ = build_campaign_combat(
        ENCOUNTERS["broom_hazard"], party, sheet, rng_seed=5
    )
    ctrl = CombatController(
        embedded=True, engine=engine, grid=grid, entities=entities, rng_seed=5
    )
    ctrl.draw(surface)
    assert ctrl.flee_rect.width > 0
    ctrl._on_click(ctrl.flee_rect.center)
    assert ctrl.fled
    assert ctrl.engine.is_finished
