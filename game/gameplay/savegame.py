"""Simple JSON save slots in saves/."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from game import config
from game.campaign.state import CampaignState
from game.characters.stats import AbilityScores, CharacterSheet
from game.gameplay.inventory import Inventory
from game.gameplay.narrator import NarratorState
from game.gameplay.party import PartyState
from game.gameplay.quests import QuestLog


SLOT_COUNT = 3


def slot_path(slot: int) -> Path:
    config.SAVES_DIR.mkdir(parents=True, exist_ok=True)
    return config.SAVES_DIR / f"slot{slot}.sav"


def list_slots() -> list[dict[str, Any]]:
    rows = []
    for i in range(1, SLOT_COUNT + 1):
        path = slot_path(i)
        if not path.exists():
            rows.append({"slot": i, "empty": True, "label": f"Слот {i}: пусто"})
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            label = data.get("label") or data.get("summary") or f"Слот {i}"
            rows.append(
                {
                    "slot": i,
                    "empty": False,
                    "label": f"Слот {i}: {label}",
                    "path": str(path),
                }
            )
        except (OSError, json.JSONDecodeError):
            rows.append({"slot": i, "empty": True, "label": f"Слот {i}: повреждён"})
    return rows


def _party_to_dict(party: PartyState) -> dict[str, Any]:
    return {
        "copper": party.inventory.copper,
        "stacks": dict(party.inventory.stacks),
        "unique_received": sorted(party.inventory.unique_received),
        "npc_memory": {k: sorted(v) for k, v in party.npc_memory.items()},
        "flags": dict(party.flags),
        "shop_stock": {shop: dict(stock) for shop, stock in party.shop_stock.items()},
        "quests": {
            "active": dict(party.quests.active),
            "done": sorted(party.quests.done),
        },
        "narrator": {
            "seen_beats": sorted(party.narrator.seen_beats),
            "line": party.narrator.line,
        },
        "xp": int(party.xp),
        "companions": [_sheet_to_dict(c) for c in party.companions],
        "looted_objects": sorted(party.looted_objects),
        "road_steps": int(party.road_steps),
        "encounter_cooldown": int(party.encounter_cooldown),
    }


def _party_from_dict(data: dict[str, Any]) -> PartyState:
    inv = Inventory(
        copper=int(data.get("copper", 1500)),
        stacks={k: int(v) for k, v in (data.get("stacks") or {}).items()},
        unique_received=set(data.get("unique_received") or []),
    )
    quests = QuestLog(
        active={k: int(v) for k, v in (data.get("quests", {}).get("active") or {}).items()},
        done=set(data.get("quests", {}).get("done") or []),
    )
    narr_raw = data.get("narrator") or {}
    narr = NarratorState(
        seen_beats=set(narr_raw.get("seen_beats") or []),
        line=str(narr_raw.get("line") or ""),
    )
    companions = [_sheet_from_dict(c) for c in (data.get("companions") or [])]
    return PartyState(
        inventory=inv,
        quests=quests,
        npc_memory={k: set(v) for k, v in (data.get("npc_memory") or {}).items()},
        flags=dict(data.get("flags") or {}),
        shop_stock={s: dict(st) for s, st in (data.get("shop_stock") or {}).items()},
        narrator=narr,
        xp=int(data.get("xp", 0)),
        companions=companions,
        looted_objects=set(data.get("looted_objects") or []),
        road_steps=int(data.get("road_steps", 0)),
        encounter_cooldown=int(data.get("encounter_cooldown", 0)),
    )


def _sheet_to_dict(sheet: CharacterSheet) -> dict[str, Any]:
    return {
        "name": sheet.name,
        "level": sheet.level,
        "race_id": sheet.race_id,
        "class_id": sheet.class_id,
        "race_name": sheet.race_name,
        "class_name": sheet.class_name,
        "abilities": sheet.abilities.as_dict(),
        "max_hp": sheet.max_hp,
        "hp": sheet.hp,
        "armor_class": sheet.armor_class,
        "attack_ability": sheet.attack_ability,
        "hit_die": sheet.hit_die,
        "speed_tiles": sheet.speed_tiles,
        "color": list(sheet.color),
        "equipped_weapon_id": sheet.equipped_weapon_id,
        "companion_id": sheet.companion_id,
        "combat_action_ids": list(sheet.combat_action_ids),
    }


def _sheet_from_dict(data: dict[str, Any]) -> CharacterSheet:
    ab = data.get("abilities") or {}
    return CharacterSheet(
        name=str(data.get("name", "Hero")),
        level=int(data.get("level", 1)),
        race_id=str(data.get("race_id", "")),
        class_id=str(data.get("class_id", "")),
        race_name=str(data.get("race_name", "")),
        class_name=str(data.get("class_name", "")),
        abilities=AbilityScores(**{k: int(ab.get(k, 10)) for k in ("str", "dex", "con", "int", "wis", "cha")}),
        max_hp=int(data.get("max_hp", 10)),
        hp=int(data.get("hp", 10)),
        armor_class=int(data.get("armor_class", 10)),
        attack_ability=str(data.get("attack_ability", "str")),
        hit_die=int(data.get("hit_die", 8)),
        speed_tiles=float(data.get("speed_tiles", 1.0)),
        color=tuple(data.get("color") or (90, 180, 255)),  # type: ignore[arg-type]
        equipped_weapon_id=str(data.get("equipped_weapon_id", "")),
        companion_id=str(data.get("companion_id", "")),
        combat_action_ids=[str(a) for a in (data.get("combat_action_ids") or [])],
    )

def save_game(
    slot: int,
    *,
    campaign: CampaignState,
    party: PartyState,
    sheet: CharacterSheet,
    player_x: float,
    player_y: float,
    map_id: str,
) -> str:
    if slot < 1 or slot > SLOT_COUNT:
        return "Неверный слот."
    payload = {
        "version": 1,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "label": f"{campaign.location.name} · {sheet.summary_line()}",
        "summary": campaign.summary_line(),
        "map_id": map_id,
        "player": {"x": player_x, "y": player_y},
        "campaign": {
            "location_id": campaign.location_id,
            "hook_id": campaign.hook_id,
            "flags": dict(campaign.flags),
            "found_artifacts": list(campaign.found_artifacts),
        },
        "party": _party_to_dict(party),
        "sheet": _sheet_to_dict(sheet),
    }
    path = slot_path(slot)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return f"Сохранено в слот {slot}."


def load_game(slot: int) -> dict[str, Any] | None:
    path = slot_path(slot)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    camp = CampaignState.new_game()
    c = data.get("campaign") or {}
    camp.location_id = str(c.get("location_id", camp.location_id))
    camp.hook_id = str(c.get("hook_id", camp.hook_id))
    camp.flags = dict(c.get("flags") or {})
    camp.found_artifacts = list(c.get("found_artifacts") or [])
    party = _party_from_dict(data.get("party") or {})
    sheet = _sheet_from_dict(data.get("sheet") or {})
    player = data.get("player") or {}
    return {
        "campaign": camp,
        "party": party,
        "sheet": sheet,
        "map_id": data.get("map_id"),
        "player_x": float(player.get("x", 0)),
        "player_y": float(player.get("y", 0)),
    }
