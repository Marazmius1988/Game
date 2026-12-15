"""Load item definitions from data/items.json."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from game import config


@dataclass(frozen=True)
class ItemDef:
    id: str
    name: str
    type: str
    notes: str = ""
    unique: bool = False
    tags: tuple[str, ...] = ()
    # prices in copper; None = not for sale
    price_cp: int | None = None
    infinite_stock: bool = False
    consumable: bool = False


def _to_cp(data: dict[str, Any]) -> int | None:
    if "price_cp" in data:
        return int(data["price_cp"])
    if "cost_cp" in data:
        return int(data["cost_cp"])
    if "cost_sp" in data:
        return int(data["cost_sp"]) * 10
    if "cost_gp" in data:
        base = float(data["cost_gp"]) * 100
        mult = float(data.get("price_multiplier", 1))
        return int(base * mult)
    return None


@lru_cache(maxsize=1)
def load_items() -> dict[str, ItemDef]:
    path = config.DATA_DIR / "items.json"
    with path.open(encoding="utf-8") as fh:
        raw = json.load(fh)["items"]
    out: dict[str, ItemDef] = {}
    for item in raw:
        out[item["id"]] = ItemDef(
            id=item["id"],
            name=item["name"],
            type=item.get("type", "misc"),
            notes=item.get("notes", ""),
            unique=bool(item.get("unique", item.get("type") == "story")),
            tags=tuple(item.get("tags", [])),
            price_cp=_to_cp(item),
            infinite_stock=bool(item.get("infinite_stock", False)),
            consumable=item.get("type") == "consumable" or bool(item.get("consumable", False)),
        )
    return out


def get_item(item_id: str) -> ItemDef:
    items = load_items()
    if item_id not in items:
        raise KeyError(item_id)
    return items[item_id]


def format_cp(cp: int) -> str:
    if cp < 0:
        return "-" + format_cp(-cp)
    gp, rem = divmod(cp, 100)
    sp, cp = divmod(rem, 10)
    parts = []
    if gp:
        parts.append(f"{gp} зм")
    if sp:
        parts.append(f"{sp} см")
    if cp or not parts:
        parts.append(f"{cp} мм")
    return " ".join(parts)
