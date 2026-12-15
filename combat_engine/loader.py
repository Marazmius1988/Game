"""
Load combat content from JSON under ``data/`` into engine models.

Does not change combat resolution — only constructs Entity / Action / BattleGrid.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid, Pos
from combat_engine.models import (
    Ability,
    Action,
    ActionType,
    Condition,
    DamageType,
    Entity,
    Stats,
)

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "data"

PLAYER_TEAM = "Герои"
ENEMY_TEAM = "Монстры"


class LoaderError(ValueError):
    """Invalid or incomplete combat content JSON."""


def _read_json(path: Path) -> Any:
    if not path.is_file():
        raise LoaderError(f"Файл не найден: {path}")
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _enum_map(enum_cls, value: str, *, field: str):
    key = str(value).strip().lower()
    for member in enum_cls:
        if member.value == key or member.name.lower() == key:
            return member
    raise LoaderError(f"Неизвестное значение {field}={value!r}")


def action_from_dict(action_id: str, data: dict[str, Any]) -> Action:
    if not isinstance(data, dict):
        raise LoaderError(f"Действие {action_id!r}: ожидался объект")
    name = data.get("name") or action_id
    action_type = _enum_map(ActionType, data.get("action_type", "action"), field="action_type")
    ability = _enum_map(Ability, data.get("ability", "str"), field="ability")
    damage_type = _enum_map(
        DamageType, data.get("damage_type", "slashing"), field="damage_type"
    )
    apply_condition = None
    if data.get("apply_condition"):
        apply_condition = _enum_map(
            Condition, data["apply_condition"], field="apply_condition"
        )
    is_attack = bool(data.get("is_attack", True))
    is_heal = bool(data.get("is_heal", False))
    if is_heal:
        is_attack = False
        damage_type = DamageType.NONE
    save_ability = None
    if data.get("save_ability"):
        save_ability = _enum_map(Ability, data["save_ability"], field="save_ability")
    save_dc = data.get("save_dc")
    tags = [str(t) for t in (data.get("tags") or [])]
    return Action(
        name=str(name),
        action_type=action_type,
        ability=ability,
        attack_bonus_extra=int(data.get("attack_bonus_extra", 0)),
        uses_proficiency=bool(data.get("uses_proficiency", True)),
        damage_formula=str(data.get("damage_formula", "1d4")),
        damage_type=damage_type,
        cooldown_turns=int(data.get("cooldown_turns", 0)),
        apply_condition=apply_condition,
        condition_duration_turns=int(data.get("condition_duration_turns", 1)),
        is_attack=is_attack,
        range_cells=int(data.get("range_cells", 1)),
        description=str(data.get("description", "")),
        save_ability=save_ability,
        save_dc=int(save_dc) if save_dc is not None else None,
        half_damage_on_save=bool(data.get("half_damage_on_save", True)),
        aoe_radius=int(data.get("aoe_radius", 0)),
        tags=tags,
    )


def copy_action(a: Action) -> Action:
    return Action(
        name=a.name,
        action_type=a.action_type,
        ability=a.ability,
        attack_bonus_extra=a.attack_bonus_extra,
        uses_proficiency=a.uses_proficiency,
        damage_formula=a.damage_formula,
        damage_type=a.damage_type,
        cooldown_turns=a.cooldown_turns,
        apply_condition=a.apply_condition,
        condition_duration_turns=a.condition_duration_turns,
        is_attack=a.is_attack,
        range_cells=a.range_cells,
        description=a.description,
        save_ability=a.save_ability,
        save_dc=a.save_dc,
        half_damage_on_save=a.half_damage_on_save,
        aoe_radius=a.aoe_radius,
        tags=list(a.tags),
    )


def load_actions(data_dir: Path | str | None = None) -> dict[str, Action]:
    root = Path(data_dir) if data_dir is not None else DEFAULT_DATA_DIR
    raw = _read_json(root / "actions.json")
    if not isinstance(raw, dict):
        raise LoaderError("actions.json: ожидался словарь id → действие")
    actions: dict[str, Action] = {}
    for action_id, payload in raw.items():
        actions[str(action_id)] = action_from_dict(str(action_id), payload)
    if not actions:
        raise LoaderError("actions.json пуст")
    return actions


def load_templates(data_dir: Path | str | None = None) -> dict[str, dict[str, Any]]:
    root = Path(data_dir) if data_dir is not None else DEFAULT_DATA_DIR
    raw = _read_json(root / "templates.json")
    if not isinstance(raw, dict):
        raise LoaderError("templates.json: ожидался словарь id → шаблон")
    required = ("category", "name", "max_hp", "ac", "stats", "actions")
    templates: dict[str, dict[str, Any]] = {}
    for tid, payload in raw.items():
        if not isinstance(payload, dict):
            raise LoaderError(f"Шаблон {tid!r}: ожидался объект")
        for key in required:
            if key not in payload:
                raise LoaderError(f"Шаблон {tid!r}: нет поля {key!r}")
        cat = str(payload["category"]).lower()
        if cat not in {"hero", "monster"}:
            raise LoaderError(f"Шаблон {tid!r}: category должна быть hero|monster")
        if not isinstance(payload["actions"], list) or not payload["actions"]:
            raise LoaderError(f"Шаблон {tid!r}: actions — непустой список id")
        stats = payload["stats"]
        if not isinstance(stats, dict):
            raise LoaderError(f"Шаблон {tid!r}: stats — объект")
        templates[str(tid)] = dict(payload)
        templates[str(tid)]["category"] = cat
    if not templates:
        raise LoaderError("templates.json пуст")
    return templates


def load_maps(data_dir: Path | str | None = None) -> dict[str, dict[str, Any]]:
    root = Path(data_dir) if data_dir is not None else DEFAULT_DATA_DIR
    raw = _read_json(root / "maps.json")
    if not isinstance(raw, dict):
        raise LoaderError("maps.json: ожидался словарь id → карта")
    maps: dict[str, dict[str, Any]] = {}
    for mid, payload in raw.items():
        if not isinstance(payload, dict):
            raise LoaderError(f"Карта {mid!r}: ожидался объект")
        for key in ("name", "width", "height", "obstacles", "hero_spawns", "enemy_spawns"):
            if key not in payload:
                raise LoaderError(f"Карта {mid!r}: нет поля {key!r}")
        w, h = int(payload["width"]), int(payload["height"])
        if w < 2 or h < 2:
            raise LoaderError(f"Карта {mid!r}: слишком маленькая")
        maps[str(mid)] = dict(payload)
    if not maps:
        raise LoaderError("maps.json пуст")
    return maps


def _stats_from_dict(data: dict[str, Any]) -> Stats:
    return Stats(
        strength=int(data.get("strength", 10)),
        dexterity=int(data.get("dexterity", 10)),
        constitution=int(data.get("constitution", 10)),
        intelligence=int(data.get("intelligence", 10)),
        wisdom=int(data.get("wisdom", 10)),
        charisma=int(data.get("charisma", 10)),
    )


def _as_pos(value: Any) -> Pos:
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return (int(value[0]), int(value[1]))
    raise LoaderError(f"Ожидалась координата [x, y], получено {value!r}")


def grid_from_map(map_data: dict[str, Any]) -> BattleGrid:
    obstacles = {_as_pos(p) for p in map_data.get("obstacles", [])}
    return BattleGrid(
        int(map_data["width"]),
        int(map_data["height"]),
        obstacles=obstacles,
    )


class ContentLibrary:
    """Cached view of actions / templates / maps from disk."""

    def __init__(self, data_dir: Path | str | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir is not None else DEFAULT_DATA_DIR
        self.actions = load_actions(self.data_dir)
        self.templates = load_templates(self.data_dir)
        self.maps = load_maps(self.data_dir)
        self._validate_refs()

    def _validate_refs(self) -> None:
        for tid, tmpl in self.templates.items():
            for aid in tmpl["actions"]:
                if aid not in self.actions:
                    raise LoaderError(
                        f"Шаблон {tid!r}: неизвестное действие {aid!r}"
                    )

    def heroes(self) -> dict[str, dict[str, Any]]:
        return {k: v for k, v in self.templates.items() if v["category"] == "hero"}

    def monsters(self) -> dict[str, dict[str, Any]]:
        return {k: v for k, v in self.templates.items() if v["category"] == "monster"}

    def create_entity_from_template(
        self,
        template_id: str,
        instance_name: str,
        team: str,
        position: tuple[int, int],
    ) -> Entity:
        if template_id not in self.templates:
            raise LoaderError(f"Неизвестный шаблон: {template_id!r}")
        tmpl = self.templates[template_id]
        actions = [copy_action(self.actions[aid]) for aid in tmpl["actions"]]
        uses_ds = tmpl.get("uses_death_saves")
        if uses_ds is None:
            uses_ds = str(tmpl.get("category", "")).lower() == "hero"
        return Entity(
            name=instance_name,
            team=team,
            max_hp=int(tmpl["max_hp"]),
            ac=int(tmpl["ac"]),
            stats=_stats_from_dict(tmpl["stats"]),
            speed_cells=int(tmpl.get("speed_cells", 6)),
            position=(int(position[0]), int(position[1])),
            proficiency_bonus=int(tmpl.get("proficiency_bonus", 2)),
            actions=actions,
            visual_id=str(tmpl.get("visual_id") or template_id),
            level=int(tmpl.get("level", 1)),
            traits=[str(t) for t in (tmpl.get("traits") or [])],
            uses_death_saves=bool(uses_ds),
        )

    def build_encounter(
        self,
        map_id: str,
        hero_ids: list[str],
        monster_ids: list[str],
        *,
        rng_seed: int | None = 42,
        hero_team: str = PLAYER_TEAM,
        monster_team: str = ENEMY_TEAM,
    ) -> tuple[CombatEngine, BattleGrid]:
        if map_id not in self.maps:
            raise LoaderError(f"Неизвестная карта: {map_id!r}")
        if not hero_ids:
            raise LoaderError("Нужен хотя бы один герой")
        if not monster_ids:
            raise LoaderError("Нужен хотя бы один монстр")

        map_data = self.maps[map_id]
        grid = grid_from_map(map_data)
        hero_spawns = [_as_pos(p) for p in map_data["hero_spawns"]]
        enemy_spawns = [_as_pos(p) for p in map_data["enemy_spawns"]]
        if len(hero_ids) > len(hero_spawns):
            raise LoaderError(
                f"Не хватает точек спавна героев ({len(hero_spawns)}) для {len(hero_ids)}"
            )
        if len(monster_ids) > len(enemy_spawns):
            raise LoaderError(
                f"Не хватает точек спавна врагов ({len(enemy_spawns)}) для {len(monster_ids)}"
            )

        entities: list[Entity] = []
        name_counts: dict[str, int] = {}
        for i, tid in enumerate(hero_ids):
            if tid not in self.templates or self.templates[tid]["category"] != "hero":
                raise LoaderError(f"Ожидался шаблон героя: {tid!r}")
            base = str(self.templates[tid]["name"])
            name_counts[base] = name_counts.get(base, 0) + 1
            n = name_counts[base]
            inst = base if n == 1 else f"{base} {n}"
            entities.append(
                self.create_entity_from_template(tid, inst, hero_team, hero_spawns[i])
            )

        for i, tid in enumerate(monster_ids):
            if tid not in self.templates or self.templates[tid]["category"] != "monster":
                raise LoaderError(f"Ожидался шаблон монстра: {tid!r}")
            base = str(self.templates[tid]["name"])
            name_counts[base] = name_counts.get(base, 0) + 1
            n = name_counts[base]
            inst = base if n == 1 else f"{base} {n}"
            entities.append(
                self.create_entity_from_template(
                    tid, inst, monster_team, enemy_spawns[i]
                )
            )

        engine = CombatEngine(entities, grid=grid, rng_seed=rng_seed)
        return engine, grid


# Module-level helpers matching the requested API ---------------------------------

_default_library: ContentLibrary | None = None


def get_library(data_dir: Path | str | None = None) -> ContentLibrary:
    global _default_library
    if data_dir is not None:
        return ContentLibrary(data_dir)
    if _default_library is None:
        _default_library = ContentLibrary()
    return _default_library


def create_entity_from_template(
    template_id: str,
    instance_name: str,
    team: str,
    position: tuple[int, int],
    *,
    data_dir: Path | str | None = None,
) -> Entity:
    return get_library(data_dir).create_entity_from_template(
        template_id, instance_name, team, position
    )


def build_encounter(
    map_id: str,
    hero_ids: list[str],
    monster_ids: list[str],
    *,
    rng_seed: int | None = 42,
    data_dir: Path | str | None = None,
) -> tuple[CombatEngine, BattleGrid]:
    return get_library(data_dir).build_encounter(
        map_id, hero_ids, monster_ids, rng_seed=rng_seed
    )
