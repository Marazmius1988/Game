"""Dialogue graph evaluation against PartyState."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from game.gameplay.dialogue_data import DIALOGUES, NPC_DIALOGUE_ID
from game.gameplay.party import PartyState
from game.gameplay.quests import QUESTS


@dataclass
class DialogueChoice:
    text: str
    next_id: str
    actions: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class DialogueView:
    npc_id: str
    title: str
    node_id: str
    text: str
    choices: list[DialogueChoice]
    open_shop: str | None = None
    travel_to: str | None = None
    combat_encounter: str | None = None
    ended: bool = False
    log: list[str] = field(default_factory=list)


def dialogue_id_for_npc(npc_object_id: str) -> str | None:
    return NPC_DIALOGUE_ID.get(npc_object_id)


def _visible(choice: dict, party: PartyState, npc_id: str) -> bool:
    if "hide_if_remembered" in choice and party.remembered(npc_id, choice["hide_if_remembered"]):
        return False
    if "hide_if_flag" in choice and party.flag(choice["hide_if_flag"]):
        return False
    if "hide_if_any_flags" in choice:
        for flag in choice["hide_if_any_flags"]:
            if party.flag(flag):
                return False
    if "hide_if_all_flags" in choice:
        flags = choice["hide_if_all_flags"]
        if flags and all(party.flag(f) for f in flags):
            return False
    if "hide_if_quest_active" in choice and party.quests.is_active(choice["hide_if_quest_active"]):
        return False
    if "hide_if_quest_done" in choice and party.quests.is_done(choice["hide_if_quest_done"]):
        return False
    if "hide_if_companion" in choice and party.has_companion(choice["hide_if_companion"]):
        return False
    if "hide_if_party_full" in choice and bool(choice.get("hide_if_party_full")):
        from game.gameplay.party import MAX_PARTY_SIZE

        if party.party_size >= MAX_PARTY_SIZE:
            return False
    if "require_flag" in choice and not party.flag(choice["require_flag"]):
        return False
    if "require_all_flags" in choice:
        for flag in choice["require_all_flags"]:
            if not party.flag(flag):
                return False
    if "require_any_flags" in choice:
        flags = choice["require_any_flags"]
        if not any(party.flag(f) for f in flags):
            return False
    if "require_quest_active" in choice and not party.quests.is_active(choice["require_quest_active"]):
        return False
    if "require_quest_done" in choice and not party.quests.is_done(choice["require_quest_done"]):
        return False
    if "require_item" in choice and not party.inventory.has(choice["require_item"]):
        return False
    if "require_remembered" in choice and not party.remembered(npc_id, choice["require_remembered"]):
        return False
    if "require_companion" in choice and not party.has_companion(choice["require_companion"]):
        return False
    if "require_not_companion" in choice and party.has_companion(choice["require_not_companion"]):
        return False
    return True


def _apply_actions(
    party: PartyState,
    npc_id: str,
    actions: list[dict[str, Any]] | None,
    *,
    sheet=None,
    rng=None,
) -> tuple[list[str], str | None, str | None, str | None, str | None]:
    """
    Returns ``(log, open_shop, travel_to, combat_encounter, redirect_next)``.

    ``redirect_next`` is set by ``ability_check`` (success/fail branch).
    """
    log: list[str] = []
    open_shop = None
    travel_to = None
    combat = None
    redirect = None
    for act in actions or []:
        op = act.get("op")
        if op == "remember":
            party.remember(npc_id, act["topic"])
        elif op == "set_flag":
            party.set_flag(act["flag"], bool(act.get("value", True)))
        elif op == "start_quest":
            log.append(party.quests.start(act["quest"], int(act.get("stage", 0))))
        elif op == "set_quest_stage":
            msg = party.quests.set_stage(act["quest"], int(act["stage"]))
            if msg:
                log.append(msg)
        elif op == "complete_quest":
            log.append(party.quests.complete(act["quest"]))
        elif op == "give_item":
            ok, msg = party.inventory.add(act["item"], int(act.get("qty", 1)))
            log.append(msg)
        elif op == "take_item":
            ok, msg = party.inventory.remove(act["item"], int(act.get("qty", 1)))
            log.append(msg)
        elif op == "add_gold":
            party.inventory.copper += int(act.get("cp", 0))
            from game.gameplay.items_catalog import format_cp

            log.append(f"Получено: {format_cp(int(act.get('cp', 0)))}.")
        elif op == "add_xp":
            amount = int(act.get("xp", 0))
            party.xp += amount
            log.append(f"Получено опыта: {amount}.")
        elif op == "open_shop":
            open_shop = act["shop"]
        elif op == "travel":
            travel_to = act["location"]
        elif op == "start_combat":
            combat = str(act.get("encounter") or "")
        elif op == "ability_check":
            from game.gameplay.ability_checks import ability_check

            if sheet is None:
                log.append("Некому бросать проверку.")
                redirect = str(act.get("fail", "END"))
            else:
                result = ability_check(
                    sheet,
                    str(act.get("ability", "cha")),
                    int(act.get("dc", 10)),
                    rng=rng,
                )
                log.append(result.detail)
                redirect = str(act.get("success" if result.ok else "fail", "END"))
        elif op == "end_prologue":
            party.set_flag("death_house_escaped")
            party.set_flag("prologue_done")
            travel_to = act.get("location", "village_barovia")
        elif op == "add_companion":
            from game.gameplay.companions import sheet_from_companion

            cid = str(act.get("companion") or act.get("id") or "")
            try:
                sheet_c = sheet_from_companion(cid)
            except KeyError:
                log.append(f"Неизвестный спутник: {cid}.")
            else:
                ok, msg = party.add_companion(sheet_c)
                log.append(msg)
                if ok:
                    party.remember(npc_id, f"recruited_{cid}")
        elif op == "remove_companion":
            ok, msg = party.remove_companion(str(act.get("companion") or act.get("id") or ""))
            log.append(msg)
    return [x for x in log if x], open_shop, travel_to, combat, redirect


def start_dialogue(npc_object_id: str, party: PartyState) -> DialogueView | None:
    did = dialogue_id_for_npc(npc_object_id)
    if not did or did not in DIALOGUES:
        return None
    data = DIALOGUES[did]
    return render_node(did, data["start"], party)


def render_node(npc_id: str, node_id: str, party: PartyState) -> DialogueView:
    data = DIALOGUES[npc_id]
    if node_id == "END":
        return DialogueView(npc_id, data["title"], node_id, "", [], ended=True)
    node = data["nodes"][node_id]
    log, shop, travel, combat, _redir = _apply_actions(party, npc_id, node.get("actions"))
    choices: list[DialogueChoice] = []
    for ch in node.get("choices", []):
        if not _visible(ch, party, npc_id):
            continue
        choices.append(
            DialogueChoice(
                text=ch["text"],
                next_id=ch.get("next", "END"),
                actions=list(ch.get("actions", [])),
            )
        )
    return DialogueView(
        npc_id=npc_id,
        title=data["title"],
        node_id=node_id,
        text=_resolve_node_text(npc_id, node_id, node["text"], party),
        choices=choices,
        open_shop=shop,
        travel_to=travel,
        combat_encounter=combat,
        ended=False,
        log=log,
    )


def _resolve_node_text(npc_id: str, node_id: str, text: str, party: PartyState) -> str:
    if text == "__ROSE_STATUS__" or (npc_id == "rose" and node_id == "status"):
        from game.gameplay.death_house_progress import rose_status_hint

        return rose_status_hint(party)
    if text == "__RITUAL_BLOCK__" or (npc_id == "dh_ritual" and node_id == "blocked"):
        from game.gameplay.death_house_progress import ritual_block_hint

        return ritual_block_hint(party) or text
    return text


def choose(
    view: DialogueView,
    index: int,
    party: PartyState,
    *,
    sheet=None,
    rng=None,
) -> DialogueView:
    if index < 0 or index >= len(view.choices):
        return view
    choice = view.choices[index]
    log, shop, travel, combat, redirect = _apply_actions(
        party, view.npc_id, choice.actions, sheet=sheet, rng=rng
    )
    nxt = redirect or choice.next_id
    if nxt == "END":
        return DialogueView(
            view.npc_id,
            view.title,
            "END",
            "",
            [],
            open_shop=shop or view.open_shop,
            travel_to=travel or view.travel_to,
            combat_encounter=combat or view.combat_encounter,
            ended=True,
            log=log,
        )
    result = render_node(view.npc_id, nxt, party)
    result.log = log + result.log
    if shop and not result.open_shop:
        result.open_shop = shop
    if travel and not result.travel_to:
        result.travel_to = travel
    if combat and not result.combat_encounter:
        result.combat_encounter = combat
    if view.travel_to and not result.travel_to:
        result.travel_to = view.travel_to
    if view.open_shop and not result.open_shop:
        result.open_shop = view.open_shop
    return result
