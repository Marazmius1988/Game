"""Story encounter table and helpers to build combat_engine fights from the campaign."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid
from combat_engine.loader import ContentLibrary
from combat_engine.models import Entity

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
    briefing: tuple[str, ...] = ()
    """Optional multi-line story card shown before the fight starts."""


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
        map_id="broom_closet",
        monster_ids=("animated_broom",),
        clear_flag="cleared_broom_hazard",
        title="Ожившая метла",
        intro="В чулане метла срывается с места. Ближний бой — или бегите (Esc).",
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
        title="Гнев Дома Дёрстов",
        ambush=True,
        intro="Дом не отпускает чужаков с правдой о ритуале.",
        briefing=(
            "Это не засада с улицы — сам особняк бьёт в ответ.",
            "После ритуала в подвале дом оживляет стражей: пустой доспех",
            "с нижних залов и тень, выползшую из склепа.",
            "Победите их, затем снова выйдите (Esc) и скажите Розе правду.",
        ),
    ),
    "assault_parriwimple": EncounterSpec(
        id="assault_parriwimple",
        map_id="open_yard",
        monster_ids=("barovian_scout",),
        clear_flag="defeated_parriwimple",
        title="Драка с Парривимплом",
        intro="Парривимпл рычит и поднимает кулаки.",
    ),
    "doru_combat": EncounterSpec(
        id="doru_combat",
        map_id="ruins",
        monster_ids=("doru",),
        clear_flag="doru_defeated",
        title="Дору",
        ambush=False,
        intro="Дору срывается с цепи жажды — клыки и слёзы в одном дыхании.",
    ),
    "stray_wolves": EncounterSpec(
        id="stray_wolves",
        map_id="open_yard",
        monster_ids=("wolf", "wolf"),
        clear_flag="cleared_stray_wolves",
        title="Голодные волки",
        ambush=True,
        intro="Волки выходят из тумана клином.",
    ),
    "fog_zombies": EncounterSpec(
        id="fog_zombies",
        map_id="ruins",
        monster_ids=("fog_zombie", "fog_zombie"),
        clear_flag="cleared_fog_zombies",
        title="Бродяги в тумане",
        ambush=True,
        intro="Мёртвые шаги настигают вас в белёсой пелене.",
    ),
    "night_patrol": EncounterSpec(
        id="night_patrol",
        map_id="open_yard",
        monster_ids=("barovian_scout", "barovian_scout"),
        clear_flag="cleared_night_patrol",
        title="Ночной патруль",
        ambush=True,
        intro="Патруль Баровии принимает вас за чудовище тумана.",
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


def hero_entity_from_sheet(
    sheet: "CharacterSheet",
    library: ContentLibrary,
    position: tuple[int, int],
    *,
    party: "PartyState | None" = None,
) -> Entity:
    """Build a combat Entity from the adventure CharacterSheet (delegates to combat_bridge)."""
    from game.gameplay.combat_bridge import entity_from_sheet
    from game.gameplay.party import PartyState as PS

    return entity_from_sheet(
        sheet,
        party=party or PS(),
        position=position,
        library=library,
    )


def build_story_combat(
    spec: EncounterSpec,
    sheet: "CharacterSheet",
    *,
    party: "PartyState | None" = None,
    rng_seed: int | None = 42,
    library: ContentLibrary | None = None,
) -> tuple[CombatEngine, BattleGrid, list[Entity]]:
    """Build fight; prefers live PartyState via combat_bridge."""
    from game.gameplay.combat_bridge import build_campaign_combat
    from game.gameplay.party import PartyState as PS

    engine, grid, entities, _mids = build_campaign_combat(
        spec,
        party or PS(),
        sheet,
        rng_seed=rng_seed,
        library=library,
    )
    return engine, grid, entities


def sync_sheet_after_combat(sheet: "CharacterSheet", hero: Entity, *, won: bool) -> None:
    """Legacy HP-only sync (prefer apply_battle_result)."""
    if won:
        sheet.hp = max(1, min(sheet.max_hp, int(hero.hp or 1)))
    else:
        sheet.hp = max(1, int(hero.hp or 1))
