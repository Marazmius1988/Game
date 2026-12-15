"""Load campaign / location definitions from data/*.json."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from game import config


@dataclass(frozen=True)
class LocationDef:
    id: str
    name: str
    chapter: int | str
    level_band: tuple[int, int]
    map_id: str | None
    tags: tuple[str, ...]
    summary: str


@dataclass(frozen=True)
class CampaignData:
    id: str
    title: str
    setting: str
    start_location_id: str
    start_hook_id: str
    use_prologue: bool
    locations: tuple[LocationDef, ...]
    raw: dict[str, Any]


def _read(name: str) -> dict[str, Any]:
    with (config.DATA_DIR / name).open(encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=1)
def load_campaign() -> CampaignData:
    camp = _read("campaign.json")
    locs_raw = _read("locations.json")["locations"]
    locations = tuple(
        LocationDef(
            id=item["id"],
            name=item["name"],
            chapter=item["chapter"],
            level_band=(int(item["level_band"][0]), int(item["level_band"][1])),
            map_id=item.get("map_id"),
            tags=tuple(item.get("tags", [])),
            summary=item.get("summary", ""),
        )
        for item in locs_raw
    )
    start = camp["start"]
    return CampaignData(
        id=camp["id"],
        title=camp["title"],
        setting=camp["setting"],
        start_location_id=start["location_id"],
        start_hook_id=start["hook_id"],
        use_prologue=bool(start.get("use_prologue", False)),
        locations=locations,
        raw=camp,
    )


def get_location(location_id: str) -> LocationDef:
    for loc in load_campaign().locations:
        if loc.id == location_id:
            return loc
    raise KeyError(f"Unknown location: {location_id}")
