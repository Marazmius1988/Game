"""
Bidirectional sync: campaign PartyState / CharacterSheet ↔ combat_engine.

No pygame imports. Consumed by CombatScene and encounters builders.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Sequence

from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid
from combat_engine.loader import (
    ENEMY_TEAM,
    PLAYER_TEAM,
    ContentLibrary,
    grid_from_map,
)
from combat_engine.models import Ability, Action, ActionType, DamageType, Entity, Stats
from game import config
from game.characters.stats import CharacterSheet
from game.combat.rules import proficiency_bonus
from game.gameplay.characters_catalog import try_get_character
from game.gameplay.items_catalog import get_item
from game.gameplay.party import PartyState
from game.gfx.character_sprites import encode_pc_visual

# Class → default combat action ids from data/actions.json
_CLASS_ACTIONS: dict[str, list[str]] = {
    "warrior": ["longsword", "shield_bash", "second_wind"],
    "rogue": ["shortbow", "dagger"],
    "mage": ["fire_bolt", "burning_hands"],
    "cleric": ["mace", "healing_word"],
    "barbarian": ["greataxe", "reckless_strike"],
    "ranger": ["shortbow", "dagger"],
    "noble": ["rapier"],
    "strongman": ["greataxe"],
}

_CLASS_TRAITS: dict[str, list[str]] = {
    "rogue": ["sneak_attack", "cunning_action"],
}

# Item id → action id when equipped / used as consumable
_WEAPON_ITEM_ACTIONS: dict[str, str] = {
    "shortsword": "shortsword",
    "rapier": "rapier",
}

_CONSUMABLE_ITEM_ACTIONS: dict[str, str] = {
    "potion_healing": "potion_healing",
}

# Template id (combat) ↔ monsters.json id (same ids preferred)
_TEMPLATE_MONSTER_ALIASES: dict[str, str] = {
    "zombie": "zombie",
    "wolf": "wolf",
    "barovian_scout": "barovian_scout",
    "goblin": "goblin",
    "animated_armor": "animated_armor",
    "animated_broom": "animated_broom",
    "shadow": "shadow",
}


@dataclass
class MonsterRewards:
    xp_reward: int = 0
    gold_reward_min: int = 0
    gold_reward_max: int = 0
    loot_table: list[str] = field(default_factory=list)


@dataclass
class BattleSyncResult:
    won: bool
    xp_gained: int = 0
    gold_cp: int = 0
    loot: list[str] = field(default_factory=list)
    potions_used: int = 0
    hero_hp: list[tuple[str, int, int]] = field(default_factory=list)  # name, hp, max
    lines: list[str] = field(default_factory=list)


@lru_cache(maxsize=1)
def _load_monsters_raw() -> dict[str, dict[str, Any]]:
    path = config.DATA_DIR / "monsters.json"
    with path.open(encoding="utf-8") as fh:
        rows = json.load(fh).get("monsters", [])
    return {str(m["id"]): m for m in rows}


def monster_rewards_for(template_or_monster_id: str) -> MonsterRewards:
    """Resolve rewards from monsters.json (safe defaults if missing)."""
    mid = _TEMPLATE_MONSTER_ALIASES.get(template_or_monster_id, template_or_monster_id)
    raw = _load_monsters_raw().get(mid) or _load_monsters_raw().get(template_or_monster_id) or {}
    xp = int(raw.get("xp_reward", raw.get("xp", 0)) or 0)
    gold = raw.get("gold_reward", 0)
    if isinstance(gold, list) and len(gold) >= 2:
        gmin, gmax = int(gold[0]), int(gold[1])
    else:
        gmin = gmax = int(gold or 0)
    loot = [str(x) for x in (raw.get("loot_table") or [])]
    return MonsterRewards(
        xp_reward=xp,
        gold_reward_min=max(0, gmin),
        gold_reward_max=max(0, gmax),
        loot_table=loot,
    )


def _copy_action(src: Action) -> Action:
    from combat_engine.loader import copy_action

    return copy_action(src)


def _ability_from_str(value: str) -> Ability:
    key = value.strip().lower()
    for member in Ability:
        if member.value == key or member.name.lower() == key:
            return member
    return Ability.STR


def _action_from_library(library: ContentLibrary, action_id: str) -> Action | None:
    if action_id not in library.actions:
        return None
    return _copy_action(library.actions[action_id])


def _weapon_action_ids(sheet: CharacterSheet, party: PartyState) -> list[str]:
    """Prefer sheet.combat_action_ids, then equipped weapon, else class defaults."""
    ids: list[str] = []
    if sheet.combat_action_ids:
        ids.extend(sheet.combat_action_ids)
    weapon_id = (sheet.equipped_weapon_id or "").strip()
    if not weapon_id and not sheet.combat_action_ids:
        for item_id in party.inventory.stacks:
            try:
                it = get_item(item_id)
            except KeyError:
                continue
            if it.type == "weapon":
                weapon_id = item_id
                break
    if weapon_id:
        raw_items = _items_combat_map()
        aid = raw_items.get(weapon_id) or _WEAPON_ITEM_ACTIONS.get(weapon_id)
        if aid:
            ids.append(aid)
    if not sheet.combat_action_ids:
        ids.extend(_CLASS_ACTIONS.get(sheet.class_id, ["fist"]))
    # Dedupe preserving order
    seen: set[str] = set()
    out: list[str] = []
    for a in ids:
        if a not in seen:
            seen.add(a)
            out.append(a)
    return out


@lru_cache(maxsize=1)
def _items_combat_map() -> dict[str, str]:
    path = config.DATA_DIR / "items.json"
    with path.open(encoding="utf-8") as fh:
        rows = json.load(fh).get("items", [])
    out: dict[str, str] = {}
    for item in rows:
        ca = item.get("combat_action")
        if ca:
            out[str(item["id"])] = str(ca)
    return out


def _consumable_actions(
    party: PartyState, library: ContentLibrary
) -> list[tuple[Action, str]]:
    """Build one combat Action per consumable stack unit (capped) with inventory tag."""
    result: list[tuple[Action, str]] = []
    for item_id, qty in party.inventory.stacks.items():
        aid = _items_combat_map().get(item_id) or _CONSUMABLE_ITEM_ACTIONS.get(item_id)
        if not aid or aid not in library.actions:
            continue
        try:
            it = get_item(item_id)
        except KeyError:
            continue
        if not it.consumable and item_id not in _CONSUMABLE_ITEM_ACTIONS:
            continue
        # Cap visible potion buttons
        for n in range(min(qty, 3)):
            action = _copy_action(library.actions[aid])
            if n > 0:
                action = Action(
                    name=f"{action.name} ({n + 1})",
                    action_type=action.action_type,
                    ability=action.ability,
                    attack_bonus_extra=action.attack_bonus_extra,
                    uses_proficiency=action.uses_proficiency,
                    damage_formula=action.damage_formula,
                    damage_type=action.damage_type,
                    cooldown_turns=action.cooldown_turns,
                    apply_condition=action.apply_condition,
                    condition_duration_turns=action.condition_duration_turns,
                    is_attack=action.is_attack,
                    range_cells=action.range_cells,
                    description=f"inventory:{item_id}",
                )
            else:
                action = Action(
                    name=action.name,
                    action_type=action.action_type,
                    ability=action.ability,
                    attack_bonus_extra=action.attack_bonus_extra,
                    uses_proficiency=action.uses_proficiency,
                    damage_formula=action.damage_formula,
                    damage_type=action.damage_type,
                    cooldown_turns=action.cooldown_turns,
                    apply_condition=action.apply_condition,
                    condition_duration_turns=action.condition_duration_turns,
                    is_attack=action.is_attack,
                    range_cells=action.range_cells,
                    description=f"inventory:{item_id}",
                )
            result.append((action, item_id))
    return result


def entity_from_sheet(
    sheet: CharacterSheet,
    *,
    party: PartyState,
    position: tuple[int, int],
    library: ContentLibrary | None = None,
    team: str = PLAYER_TEAM,
) -> Entity:
    """Convert campaign CharacterSheet (+ inventory consumables) into combat Entity."""
    lib = library or ContentLibrary()
    actions: list[Action] = []
    for aid in _weapon_action_ids(sheet, party):
        act = _action_from_library(lib, aid)
        if act is not None:
            actions.append(act)
    for act, _item_id in _consumable_actions(party, lib):
        # Only attach consumables to the primary hero (caller controls party list)
        actions.append(act)
    if not actions:
        actions.append(
            Action(
                name="Удар",
                action_type=ActionType.ACTION,
                ability=_ability_from_str(sheet.attack_ability or "str"),
                damage_formula="1d4",
                damage_type=DamageType.BLUDGEONING,
                range_cells=1,
            )
        )
    ab = sheet.abilities
    # Exploration speed_tiles ≠ combat cells; MVP combat pace is 6.
    speed_cells = 6
    # Companions use cast id; heroes encode race+class so combat UI matches WorldScene.
    if sheet.companion_id and try_get_character(sheet.companion_id):
        visual = sheet.companion_id
    else:
        visual = encode_pc_visual(sheet.race_id, sheet.class_id)
    traits = list(_CLASS_TRAITS.get(sheet.class_id, []))
    return Entity(
        name=sheet.name or "Герой",
        team=team,
        max_hp=int(sheet.max_hp),
        hp=max(0, int(sheet.hp)),
        ac=int(sheet.armor_class),
        stats=Stats(
            strength=ab.str,
            dexterity=ab.dex,
            constitution=ab.con,
            intelligence=ab.int,
            wisdom=ab.wis,
            charisma=ab.cha,
        ),
        speed_cells=speed_cells,
        position=(int(position[0]), int(position[1])),
        proficiency_bonus=proficiency_bonus(sheet.level),
        actions=actions,
        visual_id=visual,
        level=max(1, int(sheet.level)),
        traits=traits,
        uses_death_saves=True,
    )


def party_combat_sheets(party: PartyState, lead: CharacterSheet) -> list[CharacterSheet]:
    """Lead hero + optional companions on PartyState."""
    sheets = [lead]
    for companion in party.companions:
        sheets.append(companion)
    return sheets


def build_campaign_combat(
    spec: Any,
    party: PartyState,
    lead_sheet: CharacterSheet,
    *,
    rng_seed: int | None = 42,
    library: ContentLibrary | None = None,
) -> tuple[CombatEngine, BattleGrid, list[Entity], list[str]]:
    """
    Build a fight from story EncounterSpec using live party stats.

    Returns engine, grid, entities, monster_template_ids (for reward resolution).
    """
    lib = library or ContentLibrary()
    map_data = lib.maps[spec.map_id]
    grid = grid_from_map(map_data)
    hero_spawns = [tuple(p) for p in map_data["hero_spawns"]]
    enemy_spawns = [tuple(p) for p in map_data["enemy_spawns"]]

    sheets = party_combat_sheets(party, lead_sheet)
    entities: list[Entity] = []
    for i, sheet in enumerate(sheets):
        pos = hero_spawns[min(i, len(hero_spawns) - 1)]
        # Consumables only on the lead hero (avoid duplicating potion buttons)
        src_party = party if i == 0 else PartyState()
        ent = entity_from_sheet(sheet, party=src_party, position=pos, library=lib)
        if ent.hp <= 0:
            ent.hp = 1
        entities.append(ent)

    monster_ids: list[str] = []
    for i, mid in enumerate(spec.monster_ids):
        pos = enemy_spawns[min(i, len(enemy_spawns) - 1)]
        base = str(lib.templates[mid]["name"])
        name = base if i == 0 else f"{base} {i + 1}"
        entities.append(lib.create_entity_from_template(mid, name, ENEMY_TEAM, pos))
        monster_ids.append(mid)

    engine = CombatEngine(entities, grid=grid, rng_seed=rng_seed)
    return engine, grid, entities, monster_ids


def _count_potion_uses(engine: CombatEngine, hero_ids: set[str]) -> dict[str, int]:
    """Infer potion uses from Healed events (formula 2d4+2 or «Зелье» in message)."""
    used: dict[str, int] = {}
    for event in engine.event_log:
        if event.type != "Healed":
            continue
        if event.payload.get("source_id") not in hero_ids:
            continue
        formula = str(event.payload.get("formula", ""))
        if formula == "2d4+2" or "Зелье" in event.message:
            used["potion_healing"] = used.get("potion_healing", 0) + 1
    return used


def _roll_gold(rewards: MonsterRewards, rng: random.Random) -> int:
    if rewards.gold_reward_max <= 0:
        return 0
    lo = min(rewards.gold_reward_min, rewards.gold_reward_max)
    hi = max(rewards.gold_reward_min, rewards.gold_reward_max)
    return rng.randint(lo, hi)


def _roll_loot(rewards: MonsterRewards, rng: random.Random) -> list[str]:
    dropped: list[str] = []
    for item_id in rewards.loot_table:
        if rng.random() < 0.5:  # MVP: 50% per listed item
            dropped.append(item_id)
    return dropped


def apply_battle_result(
    *,
    party: PartyState,
    sheets: Sequence[CharacterSheet],
    engine: CombatEngine,
    monster_ids: Sequence[str],
    rng_seed: int | None = 42,
) -> BattleSyncResult:
    """Push combat outcome back into PartyState / CharacterSheets."""
    won = engine.winning_team == PLAYER_TEAM
    rng = random.Random(rng_seed)
    heroes = [e for e in engine.entities if e.team == PLAYER_TEAM]
    hero_ids = {e.id for e in heroes}
    result = BattleSyncResult(won=won)

    # HP sync (+ death saves aftermath)
    dead_companion_ids: list[str] = []
    for i, (sheet, ent) in enumerate(zip(sheets, heroes)):
        if getattr(ent, "is_permanently_dead", False):
            if i == 0:
                # Lead hero TPK / death → fail-forward at 1 HP
                sheet.hp = 1
            else:
                sheet.hp = 0
                if sheet.companion_id:
                    dead_companion_ids.append(sheet.companion_id)
            result.hero_hp.append((sheet.name, sheet.hp, sheet.max_hp))
            continue
        if won:
            hp = int(ent.hp or 0)
            # Unconscious but not dead → limp at 1 HP
            if hp <= 0:
                hp = 1
            sheet.hp = max(1, min(sheet.max_hp, hp))
        else:
            # Defeat: limp away with at least 1 HP (MVP fail-forward)
            sheet.hp = max(1, min(sheet.max_hp, int(ent.hp or 1) or 1))
        result.hero_hp.append((sheet.name, sheet.hp, sheet.max_hp))

    for cid in dead_companion_ids:
        party.remove_companion(cid)

    if not won:
        result.lines = [
            "Поражение…",
            f"HP: " + ", ".join(f"{n} {h}/{m}" for n, h, m in result.hero_hp),
        ]
        if dead_companion_ids:
            result.lines.append("Погибшие спутники: " + ", ".join(dead_companion_ids))
        result.lines.append("Enter / M — вернуться")
        return result

    # Consumables
    used = _count_potion_uses(engine, hero_ids)
    for item_id, qty in used.items():
        for _ in range(qty):
            ok, _msg = party.inventory.remove(item_id, 1)
            if ok:
                result.potions_used += 1

    # Rewards from defeated monsters
    xp = 0
    gold = 0
    loot: list[str] = []
    for mid in monster_ids:
        rewards = monster_rewards_for(mid)
        xp += rewards.xp_reward
        gold += _roll_gold(rewards, rng)
        loot.extend(_roll_loot(rewards, rng))

    party.xp = int(party.xp) + xp
    if gold:
        party.inventory.copper += gold  # gold_reward stored as copper pieces MVP
    for item_id in loot:
        party.inventory.add(item_id, 1)

    result.xp_gained = xp
    result.gold_cp = gold
    result.loot = loot
    result.lines = ["Победа!"]
    result.lines.append(
        "HP: " + ", ".join(f"{n} {h}/{m}" for n, h, m in result.hero_hp)
    )
    if xp:
        result.lines.append(f"Опыт: +{xp} (всего {party.xp})")
    if gold:
        from game.gameplay.items_catalog import format_cp

        result.lines.append(f"Золото: +{format_cp(gold)}")
    if loot:
        names = []
        for iid in loot:
            try:
                names.append(get_item(iid).name)
            except KeyError:
                names.append(iid)
        result.lines.append("Лут: " + ", ".join(names))
    if result.potions_used:
        result.lines.append(f"Израсходовано зелий: {result.potions_used}")
    result.lines.append("Enter / M — продолжить")
    return result
