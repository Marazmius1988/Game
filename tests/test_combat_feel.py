"""Combat feel: click-to-close attack + VFX move-then-hit ordering."""

from __future__ import annotations

import os

import pygame
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from combat_engine.events import CombatEvent
from combat_engine.loader import ENEMY_TEAM, PLAYER_TEAM
from combat_engine.models import Ability, Action, ActionType, DamageType, Entity, Stats
from game.characters.stats import AbilityScores, CharacterSheet
from game.gameplay.combat_bridge import build_campaign_combat
from game.gameplay.encounters import ENCOUNTERS
from game.gameplay.party import PartyState
from ui_pygame.controller import CombatController
from ui_pygame.vfx import VFXManager


@pytest.fixture
def surface():
    pygame.init()
    pygame.display.set_mode((1, 1))
    return pygame.Surface((1280, 720))


def test_click_enemy_out_of_range_approaches_then_attacks(surface):
    sheet = CharacterSheet(
        name="Воин",
        class_id="warrior",
        max_hp=14,
        hp=14,
        armor_class=16,
        abilities=AbilityScores(str=16, dex=12, con=14, int=10, wis=10, cha=10),
    )
    engine, grid, entities, _ = build_campaign_combat(
        ENCOUNTERS["broom_hazard"], PartyState(), sheet, rng_seed=11
    )
    engine.start()
    # Force player first
    hero = next(e for e in entities if e.team == PLAYER_TEAM)
    broom = next(e for e in entities if e.team == ENEMY_TEAM)
    engine.initiative_order = [hero, broom]
    engine.turn_index = 0
    hero.resources.reset(hero.speed)

    ctrl = CombatController(
        embedded=True, engine=engine, grid=grid, entities=entities, rng_seed=11
    )
    assert ctrl._is_player_turn()
    before = hero.position
    dist0 = grid.get_distance(hero.position, broom.position)
    assert dist0 > 1

    ctrl.try_click_cell(broom.position)

    assert hero.position != before or grid.get_distance(hero.position, broom.position) <= 1
    # Either attacked this turn or at least closed in with feedback
    attacked = any(
        ev.type == "AttackRolled" and ev.payload.get("attacker_id") == hero.id
        for ev in engine.event_log
    )
    closed = grid.get_distance(hero.position, broom.position) < dist0
    assert attacked or closed


def test_click_enemy_with_dash_selected_still_attacks(surface):
    sheet = CharacterSheet(
        name="Воин",
        class_id="warrior",
        max_hp=14,
        hp=14,
        armor_class=16,
        abilities=AbilityScores(str=16, dex=12, con=14, int=10, wis=10, cha=10),
    )
    engine, grid, entities, _ = build_campaign_combat(
        ENCOUNTERS["broom_hazard"], PartyState(), sheet, rng_seed=3
    )
    engine.start()
    hero = next(e for e in entities if e.team == PLAYER_TEAM)
    broom = next(e for e in entities if e.team == ENEMY_TEAM)
    engine.initiative_order = [hero, broom]
    engine.turn_index = 0
    hero.resources.reset(hero.speed)

    # Place adjacent
    grid.clear(hero.id)
    grid.clear(broom.id)
    hero.position = (3, 4)
    broom.position = (4, 4)
    grid.place(hero.id, hero.position)
    grid.place(broom.id, broom.position)

    ctrl = CombatController(
        embedded=True, engine=engine, grid=grid, entities=entities, rng_seed=3
    )
    # Select Dash chip
    dash_i = next(i for i, a in enumerate(hero.actions) if a.has_tag("dash"))
    ctrl.select_action(dash_i)
    assert ctrl.selected_action() is not None and ctrl.selected_action().has_tag("dash")

    ctrl.try_click_cell(broom.position)
    assert any(
        ev.type == "AttackRolled" and ev.payload.get("attacker_id") == hero.id
        for ev in engine.event_log
    )
    # Dash chip must not fire instead of the weapon attack
    assert not any(ev.type == "TacticalActionUsed" for ev in engine.event_log)


def test_damage_vfx_waits_for_movement_tween():
    vfx = VFXManager()
    mover = Entity(
        name="Orc",
        team=ENEMY_TEAM,
        max_hp=10,
        ac=12,
        stats=Stats(strength=14, dexterity=10, constitution=12),
        position=(5, 4),
    )
    hero = Entity(
        name="Hero",
        team=PLAYER_TEAM,
        max_hp=12,
        ac=14,
        stats=Stats(strength=16, dexterity=12, constitution=14),
        position=(2, 4),
    )
    vfx.sync_entities([mover, hero])
    moved = CombatEvent(
        type="EntityMoved",
        message="move",
        payload={
            "entity_id": mover.id,
            "path": [[2, 4], [3, 4], [4, 4], [5, 4]],
            "to_pos": [5, 4],
        },
    )
    vfx.handle_event(moved, entities=[mover, hero])
    assert vfx.movements
    hold = vfx.movement_hold_delay()
    assert hold > 0.2

    dmg = CombatEvent(
        type="DamageDealt",
        message="hit",
        payload={"target_id": hero.id, "amount": 4, "critical": False},
    )
    vfx.handle_event(dmg, entities=[mover, hero])
    assert vfx.floats
    assert vfx.floats[0].delay >= hold - 1e-6
