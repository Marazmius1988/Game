"""Tests for combat_engine.loader and data/*.json content."""

from __future__ import annotations

from pathlib import Path

import pytest

from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid
from combat_engine.loader import (
    DEFAULT_DATA_DIR,
    ENEMY_TEAM,
    PLAYER_TEAM,
    ContentLibrary,
    LoaderError,
    build_encounter,
    create_entity_from_template,
    load_actions,
    load_maps,
    load_templates,
)
from combat_engine.models import Ability, ActionType, DamageType


DATA = DEFAULT_DATA_DIR


def test_data_files_exist():
    assert (DATA / "actions.json").is_file()
    assert (DATA / "templates.json").is_file()
    assert (DATA / "maps.json").is_file()


def test_load_actions_maps_known_weapons():
    actions = load_actions(DATA)
    assert "longsword" in actions
    assert "shortbow" in actions
    assert "scimitar" in actions
    assert "greataxe" in actions
    assert "healing_word" in actions

    sword = actions["longsword"]
    assert sword.action_type is ActionType.ACTION
    assert sword.ability is Ability.STR
    assert sword.damage_type is DamageType.SLASHING
    assert sword.range_cells == 1
    assert sword.is_attack is True

    heal = actions["healing_word"]
    assert heal.action_type is ActionType.BONUS_ACTION
    assert heal.is_attack is False
    assert heal.damage_type is DamageType.NONE
    assert heal.range_cells >= 6


def test_load_templates_categories_and_refs():
    actions = load_actions(DATA)
    templates = load_templates(DATA)
    heroes = {k for k, v in templates.items() if v["category"] == "hero"}
    monsters = {k for k, v in templates.items() if v["category"] == "monster"}
    assert {"fighter", "archer", "cleric", "barbarian"} <= heroes
    assert {"goblin", "orc", "skeleton_archer", "ogre"} <= monsters
    for tid, tmpl in templates.items():
        for aid in tmpl["actions"]:
            assert aid in actions, f"{tid} references missing action {aid}"


def test_load_maps_have_spawns():
    maps = load_maps(DATA)
    assert len(maps) >= 2
    for mid, m in maps.items():
        assert m["width"] == 10 and m["height"] == 10
        assert len(m["hero_spawns"]) >= 1
        assert len(m["enemy_spawns"]) >= 1
        for x, y in m["obstacles"]:
            assert 0 <= x < 10 and 0 <= y < 10


def test_create_entity_from_template_maps_stats_and_actions():
    ent = create_entity_from_template(
        "fighter", "Тест-воин", PLAYER_TEAM, (1, 1), data_dir=DATA
    )
    assert ent.name == "Тест-воин"
    assert ent.team == PLAYER_TEAM
    assert ent.max_hp == 22
    assert ent.ac == 18
    assert ent.stats.strength == 16
    assert ent.position == (1, 1)
    assert any(a.name == "Длинный меч" for a in ent.actions)
    assert any(a.name == "Удар щитом" for a in ent.actions)


def test_create_cleric_has_healing_word():
    cleric = create_entity_from_template(
        "cleric", "Жрец", PLAYER_TEAM, (0, 0), data_dir=DATA
    )
    heal = next(a for a in cleric.actions if a.name == "Слово лечения")
    assert heal.is_attack is False


def test_build_encounter_places_units_on_map():
    engine, grid = build_encounter(
        "ruins",
        ["fighter", "archer"],
        ["goblin", "orc"],
        rng_seed=7,
        data_dir=DATA,
    )
    assert isinstance(engine, CombatEngine)
    assert isinstance(grid, BattleGrid)
    assert grid.width == 10
    assert (4, 4) in grid.obstacles
    heroes = [e for e in engine.entities if e.team == PLAYER_TEAM]
    monsters = [e for e in engine.entities if e.team == ENEMY_TEAM]
    assert len(heroes) == 2
    assert len(monsters) == 2
    positions = [e.position for e in engine.entities]
    assert len(positions) == len(set(positions))
    for ent in engine.entities:
        assert grid.entity_at(ent.position) == ent.id


def test_build_encounter_rejects_bad_ids():
    with pytest.raises(LoaderError):
        build_encounter("ruins", ["nope"], ["goblin"], data_dir=DATA)
    with pytest.raises(LoaderError):
        build_encounter("missing_map", ["fighter"], ["goblin"], data_dir=DATA)
    with pytest.raises(LoaderError):
        build_encounter("ruins", [], ["goblin"], data_dir=DATA)


def test_content_library_helpers():
    lib = ContentLibrary(DATA)
    assert len(lib.heroes()) >= 5  # fighter, archer, cleric, barbarian, mage, …

    assert len(lib.monsters()) >= 4
    assert "zombie" in lib.monsters()
    assert "animated_armor" in lib.monsters()
    engine, grid = lib.build_encounter(
        "open_yard", ["barbarian"], ["ogre"], rng_seed=1
    )
    assert engine.entities[0].name == "Варвар"
    assert any(e.name == "Огр" for e in engine.entities)


def test_healing_word_heals_ally():
    engine, _grid = build_encounter(
        "open_yard",
        ["cleric", "fighter"],
        ["goblin"],
        rng_seed=1,
        data_dir=DATA,
    )
    engine.start()
    cleric = next(e for e in engine.entities if e.name == "Жрец")
    fighter = next(e for e in engine.entities if e.name == "Воин")
    # Force cleric turn
    while engine.current_actor is not cleric and not engine.is_finished:
        engine.advance()
    fighter.hp = 5
    heal = next(a for a in cleric.actions if a.name == "Слово лечения")
    assert engine.execute_action(cleric, heal, fighter) is True
    assert (fighter.hp or 0) > 5
    assert any(e.type == "Healed" for e in engine.event_log)


def test_missing_file_raises(tmp_path: Path):
    with pytest.raises(LoaderError):
        load_actions(tmp_path)
