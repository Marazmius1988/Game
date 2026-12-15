"""Load races/classes from data/*.json."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from game import config


@dataclass(frozen=True)
class RaceDef:
    id: str
    name: str
    description: str
    ability_bonuses: dict[str, int]
    color: tuple[int, int, int]
    playable: bool = True


@dataclass(frozen=True)
class ClassDef:
    id: str
    name: str
    description: str
    hit_die: int
    primary_ability: str
    attack_ability: str
    base_ac: int
    ac_ability: str | None
    starting_weapon_id: str
    playable: bool = True


def _read_json(path_name: str) -> dict[str, Any]:
    path = config.DATA_DIR / path_name
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=1)
def load_races() -> tuple[RaceDef, ...]:
    raw = _read_json("races.json")["races"]
    races: list[RaceDef] = []
    for item in raw:
        color = item.get("color", [200, 200, 200])
        races.append(
            RaceDef(
                id=item["id"],
                name=item["name"],
                description=item["description"],
                ability_bonuses={k: int(v) for k, v in item.get("ability_bonuses", {}).items()},
                color=(int(color[0]), int(color[1]), int(color[2])),
                playable=bool(item.get("playable", True)),
            )
        )
    return tuple(races)


@lru_cache(maxsize=1)
def load_classes() -> tuple[ClassDef, ...]:
    raw = _read_json("classes.json")["classes"]
    classes: list[ClassDef] = []
    for item in raw:
        classes.append(
            ClassDef(
                id=item["id"],
                name=item["name"],
                description=item["description"],
                hit_die=int(item["hit_die"]),
                primary_ability=item["primary_ability"],
                attack_ability=item["attack_ability"],
                base_ac=int(item["base_ac"]),
                ac_ability=item.get("ac_ability"),
                starting_weapon_id=item.get("starting_weapon_id", "shortsword"),
                playable=bool(item.get("playable", True)),
            )
        )
    return tuple(classes)


def load_playable_races() -> tuple[RaceDef, ...]:
    return tuple(r for r in load_races() if r.playable)


def load_playable_classes() -> tuple[ClassDef, ...]:
    return tuple(c for c in load_classes() if c.playable)


def get_race(race_id: str) -> RaceDef:
    for race in load_races():
        if race.id == race_id:
            return race
    raise KeyError(f"Unknown race: {race_id}")


def get_class(class_id: str) -> ClassDef:
    for klass in load_classes():
        if klass.id == class_id:
            return klass
    raise KeyError(f"Unknown class: {class_id}")
