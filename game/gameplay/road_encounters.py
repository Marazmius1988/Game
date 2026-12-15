"""Random roadside encounters on Barovia overworld (chance + cooldown)."""

from __future__ import annotations

import random
from dataclasses import dataclass

from game.gameplay.encounters import ENCOUNTERS, EncounterSpec
from game.gameplay.party import PartyState
from game.world.map import Building, TileMap


# Steps outside safe zones between rolls; chance when the window opens.
STEPS_BETWEEN_ROLLS = 14
ENCOUNTER_CHANCE = 0.22
COOLDOWN_STEPS = 40


@dataclass(frozen=True)
class RoadEncounterDef:
    id: str
    encounter_id: str
    weight: int
    title: str
    blurb: str
    gm_beat: str = ""


ROAD_ENCOUNTERS: tuple[RoadEncounterDef, ...] = (
    RoadEncounterDef(
        id="stray_wolves",
        encounter_id="stray_wolves",
        weight=3,
        title="Голодные волки",
        blurb="Из тумана доносится рычание. Серые тени кружат у обочины.",
        gm_beat="road_wolves",
    ),
    RoadEncounterDef(
        id="fog_zombies",
        encounter_id="fog_zombies",
        weight=2,
        title="Бродяги в тумане",
        blurb="Шаги без дыхания. В белёсой пелене качаются фигуры с пустыми глазами.",
        gm_beat="road_zombies",
    ),
    RoadEncounterDef(
        id="night_patrol",
        encounter_id="night_patrol",
        weight=2,
        title="Ночной патруль",
        blurb="Факелы и грубые окрики: деревенский патруль решил, что вы — добыча тумана.",
        gm_beat="road_patrol",
    ),
)


def building_safe_radius(building: Building, tx: int, ty: int, radius: int = 2) -> bool:
    for y in range(building.y - radius, building.y + building.h + radius):
        for x in range(building.x - radius, building.x + building.w + radius):
            if x == tx and y == ty:
                return True
    # Chebyshev near footprint
    cx0, cx1 = building.x, building.x + building.w - 1
    cy0, cy1 = building.y, building.y + building.h - 1
    dx = 0 if cx0 <= tx <= cx1 else min(abs(tx - cx0), abs(tx - cx1))
    dy = 0 if cy0 <= ty <= cy1 else min(abs(ty - cy0), abs(ty - cy1))
    return max(dx, dy) <= radius


def in_safe_zone(tilemap: TileMap, tx: int, ty: int) -> bool:
    """Near interactive buildings = village core (no random fights)."""
    for b in tilemap.buildings:
        if not b.interactive:
            continue
        if building_safe_radius(b, tx, ty, radius=2):
            return True
    return False


def pick_road_encounter(rng: random.Random) -> RoadEncounterDef:
    total = sum(e.weight for e in ROAD_ENCOUNTERS)
    roll = rng.randrange(total)
    acc = 0
    for enc in ROAD_ENCOUNTERS:
        acc += enc.weight
        if roll < acc:
            return enc
    return ROAD_ENCOUNTERS[0]


def encounter_spec(defn: RoadEncounterDef) -> EncounterSpec:
    return ENCOUNTERS[defn.encounter_id]


def tick_road_steps(
    party: PartyState,
    *,
    safe: bool,
    rng: random.Random | None = None,
) -> RoadEncounterDef | None:
    """
    Call once per tile step on the overworld.

    Returns a road encounter definition when a fight event should fire.
    """
    if safe:
        return None
    if party.encounter_cooldown > 0:
        party.encounter_cooldown -= 1
        return None

    party.road_steps += 1
    if party.road_steps < STEPS_BETWEEN_ROLLS:
        return None
    party.road_steps = 0
    r = rng or random.Random()
    if r.random() >= ENCOUNTER_CHANCE:
        return None
    party.encounter_cooldown = COOLDOWN_STEPS
    return pick_road_encounter(r)
