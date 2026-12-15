"""Story encounter table and helpers to build combat_engine fights from the campaign."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid
from combat_engine.loader import (
    ENEMY_TEAM,
    PLAYER_TEAM,
    ContentLibrary,
    grid_from_map,
)
from combat_engine.models import Ability, Action, ActionType, DamageType, Entity, Stats

if TYPE_CHECKING:
    from game.characters.stats import CharacterSheet
    from game.gameplay.party import PartyState


# NPCs whose death/assault would break quest gates — cannot be attacked by the player.
PLOT_CRITICAL_NPCS = frozenset(
    {
        "rose",
        "thorn",
        "ireena",
        "ismark",
        "donavich",
        "mad_mary_npc",
        "bildrath_npc",
        "arik",
        "vistani_1",
        "vistani_2",
        "vistani_3",
        "nursemaid",
        "dh_ritual",
    }
)

# Optional / non-gating NPCs the player may assault (F).
ASSAULTABLE_NPC_ENCOUNTER = {
    "parriwimple": "assault_parriwimple",
}


@dataclass(frozen=True)
class EncounterSpec:
    id: str
    map_id: str
    monster_ids: tuple[str, ...]
    clear_flag: str
    title: str
    ambush: bool = False
    intro: str = ""


ENCOUNTERS: dict[str, EncounterSpec] = {
    "armor_hazard": EncounterSpec(
        id="armor_hazard",
        map_id="ruins",
        monster_ids=("animated_armor",),
        clear_flag="cleared_armor_hazard",
        title="Оживший доспех",
        intro="Пустой доспех шагает навстречу.",
    ),
    "broom_hazard": EncounterSpec(
        id="broom_hazard",
        map_id="narrow_bridge",
        monster_ids=("animated_broom",),
        clear_flag="cleared_broom_hazard",
        title="Ожившая метла",
        intro="Метла срывается с места и бьёт сама.",
    ),
    "shadow_hazard": EncounterSpec(
        id="shadow_hazard",
        map_id="ruins",
        monster_ids=("shadow",),
        clear_flag="cleared_shadow_hazard",
        title="Тень подвала",
        intro="Тень отделяется от колонны.",
    ),
    "strahd_zombie_0": EncounterSpec(
        id="strahd_zombie_0",
        map_id="ruins",
        monster_ids=("zombie",),
        clear_flag="cleared_zombie_house_w",
        title="Зомби Страда",
        ambush=True,
        intro="В доме уже ждут. Труп поднимается.",
    ),
    "strahd_zombie_1": EncounterSpec(
        id="strahd_zombie_1",
        map_id="ruins",
        monster_ids=("zombie",),
        clear_flag="cleared_zombie_house_n",
        title="Зомби Страда",
        ambush=True,
        intro="Вонь и шорох — дом не пуст.",
    ),
    "strahd_zombie_2": EncounterSpec(
        id="strahd_zombie_2",
        map_id="ruins",
        monster_ids=("zombie",),
        clear_flag="cleared_zombie_house_e",
        title="Зомби Страда",
        ambush=True,
        intro="Доски пола скрипят под чужой ногой.",
    ),
    "house_wrath": EncounterSpec(
        id="house_wrath",
        map_id="ruins",
        monster_ids=("animated_armor", "shadow"),
        clear_flag="cleared_house_wrath",
        title="Гнев Дома",
        ambush=True,
        intro="Дом не отпускает. Тени и железо встают на пороге.",
    ),
    "assault_parriwimple": EncounterSpec(
        id="assault_parriwimple",
        map_id="open_yard",
        monster_ids=("barovian_scout",),
        clear_flag="defeated_parriwimple",
        title="Драка с Парривимплом",
        intro="Парривимпл рычит и поднимает кулаки.",
    ),
}

# Interior id → auto-ambush encounter when entering (if not cleared).
INTERIOR_AMBUSH: dict[str, str] = {
    "zombie_house_w": "strahd_zombie_0",
    "zombie_house_n": "strahd_zombie_1",
    "zombie_house_e": "strahd_zombie_2",
}

# Hazard / object id → encounter id
HAZARD_ENCOUNTER: dict[str, str] = {
    "armor_hazard": "armor_hazard",
    "broom_hazard": "broom_hazard",
    "shadow_hazard": "shadow_hazard",
    "strahd_zombie_0": "strahd_zombie_0",
    "strahd_zombie_1": "strahd_zombie_1",
    "strahd_zombie_2": "strahd_zombie_2",
}


def is_plot_critical(npc_id: str) -> bool:
    return npc_id in PLOT_CRITICAL_NPCS


def encounter_for_hazard(object_id: str) -> EncounterSpec | None:
    eid = HAZARD_ENCOUNTER.get(object_id)
    return ENCOUNTERS.get(eid) if eid else None


def ambush_for_interior(interior_id: str, party: "PartyState") -> EncounterSpec | None:
    eid = INTERIOR_AMBUSH.get(interior_id)
    if not eid:
        return None
    spec = ENCOUNTERS[eid]
    if party.flag(spec.clear_flag):
        return None
    return spec


def assault_encounter_for_npc(npc_id: str) -> EncounterSpec | None:
    if is_plot_critical(npc_id):
        return None
    eid = ASSAULTABLE_NPC_ENCOUNTER.get(npc_id)
    return ENCOUNTERS.get(eid) if eid else None


def _class_action_ids(class_id: str) -> list[str]:
    if class_id == "warrior":
        return ["longsword", "shield_bash"]
    if class_id == "rogue":
        return ["shortbow", "dagger"]
    if class_id == "mage":
        return ["arcane_bolt", "dagger"]
    return ["longsword", "fist"]


def hero_entity_from_sheet(sheet: "CharacterSheet", library: ContentLibrary, position: tuple[int, int]) -> Entity:
    """Build a combat Entity from the adventure CharacterSheet (solo MVP)."""
    actions: list[Action] = []
    for aid in _class_action_ids(sheet.class_id):
        if aid not in library.actions:
            continue
        src = library.actions[aid]
        actions.append(
            Action(
                name=src.name,
                action_type=src.action_type,
                ability=src.ability,
                attack_bonus_extra=src.attack_bonus_extra,
                uses_proficiency=src.uses_proficiency,
                damage_formula=src.damage_formula,
                damage_type=src.damage_type,
                cooldown_turns=src.cooldown_turns,
                apply_condition=src.apply_condition,
                condition_duration_turns=src.condition_duration_turns,
                is_attack=src.is_attack,
                range_cells=src.range_cells,
                description=src.description,
            )
        )
    if not actions:
        actions = [
            Action(
                name="Удар",
                action_type=ActionType.ACTION,
                ability=Ability.STR,
                damage_formula="1d6+1",
                damage_type=DamageType.BLUDGEONING,
                range_cells=1,
            )
        ]
    ab = sheet.abilities
    return Entity(
        name=sheet.name or "Герой",
        team=PLAYER_TEAM,
        max_hp=int(sheet.max_hp),
        hp=max(1, int(sheet.hp)),
        ac=int(sheet.armor_class),
        stats=Stats(
            strength=ab.str,
            dexterity=ab.dex,
            constitution=ab.con,
            intelligence=ab.int,
            wisdom=ab.wis,
            charisma=ab.cha,
        ),
        speed_cells=6,
        position=position,
        proficiency_bonus=2,
        actions=actions,
    )


def build_story_combat(
    spec: EncounterSpec,
    sheet: "CharacterSheet",
    *,
    rng_seed: int | None = 42,
    library: ContentLibrary | None = None,
) -> tuple[CombatEngine, BattleGrid, list[Entity]]:
    lib = library or ContentLibrary()
    if spec.map_id not in lib.maps:
        raise KeyError(f"Unknown combat map: {spec.map_id}")
    map_data = lib.maps[spec.map_id]
    grid = grid_from_map(map_data)
    hero_spawns = [tuple(p) for p in map_data["hero_spawns"]]
    enemy_spawns = [tuple(p) for p in map_data["enemy_spawns"]]
    hero = hero_entity_from_sheet(sheet, lib, hero_spawns[0])
    entities: list[Entity] = [hero]
    for i, mid in enumerate(spec.monster_ids):
        pos = enemy_spawns[min(i, len(enemy_spawns) - 1)]
        base_name = str(lib.templates[mid]["name"])
        name = base_name if i == 0 else f"{base_name} {i + 1}"
        entities.append(
            lib.create_entity_from_template(mid, name, ENEMY_TEAM, pos)
        )
    engine = CombatEngine(entities, grid=grid, rng_seed=rng_seed)
    return engine, grid, entities


def sync_sheet_after_combat(sheet: "CharacterSheet", hero: Entity, *, won: bool) -> None:
    if won:
        sheet.hp = max(1, min(sheet.max_hp, int(hero.hp or 1)))
    else:
        sheet.hp = max(1, int(hero.hp or 1))  # survive with 1 HP after defeat (MVP)
