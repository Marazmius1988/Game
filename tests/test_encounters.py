"""Story encounter wiring (hazards, ambush, plot-critical NPCs)."""

from __future__ import annotations

import pygame

from game.characters.stats import AbilityScores, CharacterSheet
from game.gameplay.encounters import (
    PLOT_CRITICAL_NPCS,
    ambush_for_interior,
    assault_encounter_for_npc,
    build_story_combat,
    encounter_for_hazard,
    is_plot_critical,
)
from game.gameplay.party import PartyState
from game.scenes.combat_scene import CombatScene
from game.scenes.world import WorldScene


def setup_module():
    pygame.init()
    pygame.display.set_mode((1, 1))


def test_death_house_hazards_mapped():
    for hid in ("armor_hazard", "broom_hazard", "shadow_hazard"):
        spec = encounter_for_hazard(hid)
        assert spec is not None
        assert spec.clear_flag.startswith("cleared_")


def test_zombie_house_ambush():
    party = PartyState()
    for iid in ("zombie_house_w", "zombie_house_n", "zombie_house_e"):
        spec = ambush_for_interior(iid, party)
        assert spec is not None
        assert spec.ambush
        party.set_flag(spec.clear_flag)
        assert ambush_for_interior(iid, party) is None


def test_plot_critical_cannot_assault():
    for npc in ("rose", "thorn", "ireena", "ismark", "donavich", "bildrath_npc"):
        assert is_plot_critical(npc)
        assert assault_encounter_for_npc(npc) is None
    assert "parriwimple" not in PLOT_CRITICAL_NPCS
    assert assault_encounter_for_npc("parriwimple") is not None


def test_build_story_combat_uses_sheet_hp():
    sheet = CharacterSheet(
        name="Тест",
        class_id="warrior",
        max_hp=15,
        hp=12,
        armor_class=14,
        abilities=AbilityScores(str=16, dex=12, con=14, int=10, wis=10, cha=10),
    )
    engine, grid, entities = build_story_combat(
        encounter_for_hazard("armor_hazard"),  # type: ignore[arg-type]
        sheet,
        rng_seed=1,
    )
    hero = entities[0]
    assert hero.name == "Тест"
    assert hero.hp == 12
    assert hero.max_hp == 15
    assert any(e.name == "Оживший доспех" for e in entities)
    assert grid.width == 10
    engine.start()
    assert not engine.is_finished


def test_combat_scene_finishes_to_host():
    sheet = CharacterSheet(name="Герой", class_id="rogue", max_hp=10, hp=10, armor_class=13)
    world = WorldScene(sheet)
    from game.gameplay.encounters import ENCOUNTERS

    scene = CombatScene(world, ENCOUNTERS["broom_hazard"], rng_seed=2)
    # Force finish
    scene.ctrl.engine._finish("Герои")  # noqa: SLF001
    scene.ctrl.request_return = True
    nxt = scene.update(0.016)
    assert nxt is world
    assert world.party.flag("cleared_broom_hazard")
