"""Action help text + encounter briefing for story fights."""

from __future__ import annotations

import os

import pygame
import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from combat_engine.loader import ContentLibrary
from game.characters.stats import AbilityScores, CharacterSheet
from game.gameplay.encounters import ENCOUNTERS
from game.scenes.combat_scene import CombatScene
from game.scenes.world import WorldScene
from ui_pygame.action_help import format_action_help


def test_format_action_help_covers_attack_and_tactics():
    lib = ContentLibrary()
    sword = lib.actions["longsword"]
    title, meta, desc = format_action_help(sword)
    assert title == "Длинный меч"
    assert "атака" in meta
    assert "1d8" in meta
    assert desc

    dash = lib.actions["dash"]
    _, meta2, desc2 = format_action_help(dash)
    assert "движение" in meta2.lower() or "+" in meta2
    assert "дальше" in desc2.lower() or "движение" in desc2.lower()


def test_house_wrath_is_scripted_death_house_fight():
    spec = ENCOUNTERS["house_wrath"]
    assert spec.title.startswith("Гнев")
    assert "animated_armor" in spec.monster_ids
    assert "shadow" in spec.monster_ids
    assert len(spec.briefing) >= 2
    assert any("ритуал" in line.lower() or "особняк" in line.lower() for line in spec.briefing)


@pytest.fixture
def surface():
    pygame.init()
    pygame.display.set_mode((1, 1))
    return pygame.Surface((1280, 720))


def test_combat_scene_opens_briefing_with_foe_names(surface):
    sheet = CharacterSheet(
        name="Герой",
        class_id="warrior",
        max_hp=12,
        hp=12,
        armor_class=14,
        abilities=AbilityScores(str=16, dex=12, con=14, int=10, wis=10, cha=10),
    )
    world = WorldScene(sheet)
    scene = CombatScene(world, ENCOUNTERS["house_wrath"], rng_seed=1)
    assert scene.ctrl.briefing_open
    text = " ".join(scene.ctrl.briefing_lines)
    assert "доспех" in text.lower() or "Тень" in text or "тень" in text.lower()
    scene.ctrl.dismiss_briefing()
    assert not scene.ctrl.briefing_open


def test_help_action_follows_hover(surface):
    sheet = CharacterSheet(
        name="Герой",
        class_id="warrior",
        max_hp=12,
        hp=12,
        armor_class=14,
        abilities=AbilityScores(str=16, dex=12, con=14, int=10, wis=10, cha=10),
    )
    world = WorldScene(sheet)
    scene = CombatScene(world, ENCOUNTERS["broom_hazard"], rng_seed=2)
    scene.ctrl.dismiss_briefing()
    scene.ctrl.draw(surface)
    assert scene.ctrl.help_action() is not None
    if len(scene.ctrl.action_rects) >= 2:
        scene.ctrl.hover_action_index = 1
        assert scene.ctrl.help_action() is scene.ctrl.engine.current_actor.actions[1]
