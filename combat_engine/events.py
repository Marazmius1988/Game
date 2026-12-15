"""Combat event models and a simple publish/subscribe bus."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Iterator
from uuid import uuid4


@dataclass(frozen=True)
class CombatEvent:
    """Base combat event — UI/log consumers read ``type`` and fields."""

    type: str
    message: str
    payload: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


def turn_started(*, round_number: int, entity_id: str, entity_name: str) -> CombatEvent:
    return CombatEvent(
        type="TurnStarted",
        message=f"Ход: {entity_name} (раунд {round_number})",
        payload={
            "round": round_number,
            "entity_id": entity_id,
            "entity_name": entity_name,
        },
    )


def turn_skipped(*, entity_id: str, entity_name: str, reason: str) -> CombatEvent:
    return CombatEvent(
        type="TurnSkipped",
        message=f"{entity_name} пропускает ход ({reason})",
        payload={"entity_id": entity_id, "entity_name": entity_name, "reason": reason},
    )


def initiative_rolled(
    *, entity_id: str, entity_name: str, total: int, dex_mod: int, d20: int
) -> CombatEvent:
    return CombatEvent(
        type="InitiativeRolled",
        message=f"Инициатива {entity_name}: {d20}{dex_mod:+d} = {total}",
        payload={
            "entity_id": entity_id,
            "entity_name": entity_name,
            "total": total,
            "dex_mod": dex_mod,
            "d20": d20,
        },
    )


def attack_rolled(
    *,
    attacker_id: str,
    attacker_name: str,
    target_id: str,
    target_name: str,
    action_name: str,
    d20: int,
    bonus: int,
    total: int,
    ac: int,
    hit: bool,
    is_crit: bool,
    is_fumble: bool,
    mode: str,
    faces: list[int],
    cover_bonus: int = 0,
) -> CombatEvent:
    outcome = "крит!" if is_crit else ("промах (1)" if is_fumble else ("попадание" if hit else "промах"))
    cover_note = f" (укрытие +{cover_bonus} AC)" if cover_bonus else ""
    return CombatEvent(
        type="AttackRolled",
        message=(
            f"{attacker_name} → {target_name} [{action_name}]: "
            f"d20={d20}{bonus:+d}={total} vs AC {ac}{cover_note} — {outcome}"
        ),
        payload={
            "attacker_id": attacker_id,
            "attacker_name": attacker_name,
            "target_id": target_id,
            "target_name": target_name,
            "action_name": action_name,
            "d20": d20,
            "bonus": bonus,
            "total": total,
            "ac": ac,
            "hit": hit,
            "is_crit": is_crit,
            "is_fumble": is_fumble,
            "mode": mode,
            "faces": faces,
            "cover_bonus": cover_bonus,
        },
    )


def damage_dealt(
    *,
    source_id: str,
    source_name: str,
    target_id: str,
    target_name: str,
    amount: int,
    damage_type: str,
    formula: str,
    faces: list[int],
    critical: bool,
    target_hp: int,
) -> CombatEvent:
    crit = " (крит)" if critical else ""
    return CombatEvent(
        type="DamageDealt",
        message=f"{source_name} наносит {amount} {damage_type}{crit} → {target_name} (HP {target_hp})",
        payload={
            "source_id": source_id,
            "source_name": source_name,
            "target_id": target_id,
            "target_name": target_name,
            "amount": amount,
            "damage_type": damage_type,
            "formula": formula,
            "faces": faces,
            "critical": critical,
            "target_hp": target_hp,
        },
    )


def condition_applied(
    *,
    target_id: str,
    target_name: str,
    condition: str,
    duration_turns: int,
    source_name: str,
) -> CombatEvent:
    return CombatEvent(
        type="ConditionApplied",
        message=f"{target_name}: {condition} на {duration_turns} ход(а) (от {source_name})",
        payload={
            "target_id": target_id,
            "target_name": target_name,
            "condition": condition,
            "duration_turns": duration_turns,
            "source_name": source_name,
        },
    )


def condition_expired(*, target_id: str, target_name: str, condition: str) -> CombatEvent:
    return CombatEvent(
        type="ConditionExpired",
        message=f"{target_name}: {condition} спадает",
        payload={
            "target_id": target_id,
            "target_name": target_name,
            "condition": condition,
        },
    )


def entity_died(*, entity_id: str, entity_name: str, team: str) -> CombatEvent:
    return CombatEvent(
        type="EntityDied",
        message=f"{entity_name} повержен(а)",
        payload={"entity_id": entity_id, "entity_name": entity_name, "team": team},
    )


def entity_downed(*, entity_id: str, entity_name: str, team: str) -> CombatEvent:
    return CombatEvent(
        type="EntityDowned",
        message=f"{entity_name} без сознания (0 HP) — спасброски от смерти",
        payload={"entity_id": entity_id, "entity_name": entity_name, "team": team},
    )


def death_save_rolled(
    *,
    entity_id: str,
    entity_name: str,
    roll: int,
    successes: int,
    failures: int,
    is_stabilized: bool,
    is_dead: bool,
    revived_with_1hp: bool,
) -> CombatEvent:
    if revived_with_1hp:
        detail = "натуральная 20 — встаёт с 1 HP!"
    elif is_dead:
        detail = "3 провала — смерть"
    elif is_stabilized:
        detail = "3 успеха — стабилизирован"
    elif roll == 1:
        detail = "натуральная 1 — +2 провала"
    elif roll >= 10:
        detail = "+1 успех"
    else:
        detail = "+1 провал"
    return CombatEvent(
        type="DeathSaveRolled",
        message=(
            f"{entity_name}: спасбросок от смерти d20={roll} — {detail} "
            f"(успехи {successes}/3, провалы {failures}/3)"
        ),
        payload={
            "entity_id": entity_id,
            "entity_name": entity_name,
            "roll": roll,
            "successes": successes,
            "failures": failures,
            "is_stabilized": is_stabilized,
            "is_dead": is_dead,
            "revived_with_1hp": revived_with_1hp,
        },
    )


def combat_started(*, teams: dict[str, list[str]]) -> CombatEvent:
    return CombatEvent(
        type="CombatStarted",
        message="Бой начался",
        payload={"teams": teams},
    )


def combat_ended(*, winning_team: str | None, rounds: int) -> CombatEvent:
    if winning_team:
        msg = f"Бой окончен. Победа: {winning_team} (раундов: {rounds})"
    else:
        msg = f"Бой окончен ничьей (раундов: {rounds})"
    return CombatEvent(
        type="CombatEnded",
        message=msg,
        payload={"winning_team": winning_team, "rounds": rounds},
    )


def action_failed(*, actor_name: str, reason: str) -> CombatEvent:
    return CombatEvent(
        type="ActionFailed",
        message=f"{actor_name}: действие невозможно — {reason}",
        payload={"actor_name": actor_name, "reason": reason},
    )


def healed(
    *,
    source_id: str,
    source_name: str,
    target_id: str,
    target_name: str,
    amount: int,
    formula: str,
    target_hp: int,
) -> CombatEvent:
    return CombatEvent(
        type="Healed",
        message=f"{source_name} лечит {target_name} на {amount} ({formula}) → HP {target_hp}",
        payload={
            "source_id": source_id,
            "source_name": source_name,
            "target_id": target_id,
            "target_name": target_name,
            "amount": amount,
            "formula": formula,
            "target_hp": target_hp,
        },
    )


def round_started(*, round_number: int) -> CombatEvent:
    return CombatEvent(
        type="RoundStarted",
        message=f"=== Раунд {round_number} ===",
        payload={"round": round_number},
    )


def saving_throw_rolled(
    *,
    target_id: str,
    target_name: str,
    ability: str,
    d20: int,
    modifier: int,
    total: int,
    dc: int,
    success: bool,
    source_name: str = "",
    action_name: str = "",
) -> CombatEvent:
    outcome = "успех" if success else "провал"
    return CombatEvent(
        type="SavingThrowRolled",
        message=(
            f"{target_name}: спасбросок {ability.upper()} "
            f"d20={d20}{modifier:+d}={total} vs DC {dc} — {outcome}"
        ),
        payload={
            "target_id": target_id,
            "target_name": target_name,
            "ability": ability,
            "d20": d20,
            "modifier": modifier,
            "total": total,
            "dc": dc,
            "success": success,
            "source_name": source_name,
            "action_name": action_name,
        },
    )


def sneak_attack_applied(
    *,
    attacker_id: str,
    attacker_name: str,
    target_id: str,
    target_name: str,
    amount: int,
    formula: str,
    reason: str,
) -> CombatEvent:
    return CombatEvent(
        type="SneakAttackApplied",
        message=(
            f"{attacker_name}: атака исподтишка +{amount} ({formula}) → {target_name} [{reason}]"
        ),
        payload={
            "attacker_id": attacker_id,
            "attacker_name": attacker_name,
            "target_id": target_id,
            "target_name": target_name,
            "amount": amount,
            "formula": formula,
            "reason": reason,
        },
    )


def aoe_resolved(
    *,
    source_id: str,
    source_name: str,
    action_name: str,
    origin: tuple[int, int],
    radius: int,
    target_ids: list[str],
) -> CombatEvent:
    return CombatEvent(
        type="AoeResolved",
        message=(
            f"{source_name}: {action_name} по клетке {origin} "
            f"(радиус {radius}, целей: {len(target_ids)})"
        ),
        payload={
            "source_id": source_id,
            "source_name": source_name,
            "action_name": action_name,
            "origin": list(origin),
            "radius": radius,
            "target_ids": list(target_ids),
        },
    )


def entity_moved(
    *,
    entity_id: str,
    entity_name: str,
    from_pos: tuple[int, int],
    to_pos: tuple[int, int],
    path: list[tuple[int, int]],
    movement_spent: int,
) -> CombatEvent:
    return CombatEvent(
        type="EntityMoved",
        message=(
            f"{entity_name} перемещается {from_pos} → {to_pos} "
            f"({movement_spent} кл.)"
        ),
        payload={
            "entity_id": entity_id,
            "entity_name": entity_name,
            "from_pos": list(from_pos),
            "to_pos": list(to_pos),
            "path": [list(p) for p in path],
            "movement_spent": movement_spent,
        },
    )


def opportunity_attack_triggered(
    *,
    attacker_id: str,
    attacker_name: str,
    target_id: str,
    target_name: str,
    cell: tuple[int, int],
) -> CombatEvent:
    return CombatEvent(
        type="OpportunityAttackTriggered",
        message=(
            f"Атака по возможности: {attacker_name} → {target_name} "
            f"(выход из {cell})"
        ),
        payload={
            "attacker_id": attacker_id,
            "attacker_name": attacker_name,
            "target_id": target_id,
            "target_name": target_name,
            "cell": list(cell),
        },
    )


def tactical_action_used(
    *,
    actor_id: str,
    actor_name: str,
    action_name: str,
    tag: str,
    detail: str = "",
) -> CombatEvent:
    msg = f"{actor_name}: {action_name}"
    if detail:
        msg = f"{msg} — {detail}"
    return CombatEvent(
        type="TacticalActionUsed",
        message=msg,
        payload={
            "actor_id": actor_id,
            "actor_name": actor_name,
            "action_name": action_name,
            "tag": tag,
            "detail": detail,
        },
    )


EventHandler = Callable[[CombatEvent], None]


class EventBus:
    """
    Simple event dispatcher + in-memory log.

    External UI can ``subscribe`` or read ``events`` after the fact.
    """

    def __init__(self) -> None:
        self._events: list[CombatEvent] = []
        self._handlers: list[EventHandler] = []

    @property
    def events(self) -> list[CombatEvent]:
        return list(self._events)

    def clear(self) -> None:
        self._events.clear()

    def subscribe(self, handler: EventHandler) -> None:
        self._handlers.append(handler)

    def unsubscribe(self, handler: EventHandler) -> None:
        self._handlers = [h for h in self._handlers if h is not handler]

    def emit(self, event: CombatEvent) -> CombatEvent:
        self._events.append(event)
        for handler in list(self._handlers):
            handler(event)
        return event

    def __iter__(self) -> Iterator[CombatEvent]:
        return iter(self._events)

    def of_type(self, event_type: str) -> list[CombatEvent]:
        return [e for e in self._events if e.type == event_type]
