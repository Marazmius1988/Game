"""
Turn-based combat engine (D&D 5e SRD MVP).

No UI dependencies. Drive the fight via ``start``, ``execute_action``,
``end_turn`` / ``advance``, and read ``event_bus``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from combat_engine.dice import DiceRoller, RollMode
from combat_engine import events as ev
from combat_engine.events import CombatEvent, EventBus
from combat_engine.grid import BattleGrid, Pos, chebyshev
from combat_engine.models import (
    Action,
    ActionType,
    Condition,
    DamageType,
    Entity,
    active_combatants,
    living,
)
from combat_engine.tactics import basic_melee_action, ensure_tactical_actions


class OutOfRangeError(ValueError):
    """Target is farther than the action's ``range_cells`` on the battle grid."""


class MovementError(ValueError):
    """Illegal or impossible move on the battle grid."""


@dataclass
class CombatResult:
    """Final outcome of an encounter."""

    winning_team: str | None
    rounds: int
    events: list[CombatEvent]


class CombatEngine:
    """
    Manages initiative, rounds, action economy, attacks, and win checks.

    Typical flow::

        engine = CombatEngine(combatants)
        engine.start()
        while not engine.is_finished:
            actor = engine.current_actor
            if actor and actor.can_act():
                engine.execute_action(actor, action, target)
            engine.end_turn()
    """

    def __init__(
        self,
        entities: Sequence[Entity],
        *,
        grid: BattleGrid | None = None,
        rng_seed: int | None = None,
        event_bus: EventBus | None = None,
        max_rounds: int = 50,
    ) -> None:
        if len(entities) < 2:
            raise ValueError("Need at least two combatants")
        self.entities: list[Entity] = list(entities)
        self.grid = grid
        self.dice = DiceRoller(rng=__import__("random").Random(rng_seed))
        self.event_bus = event_bus or EventBus()
        self.max_rounds = max_rounds
        self.round_number = 0
        self.turn_index = 0
        self.initiative_order: list[Entity] = []
        self._started = False
        self._finished = False
        self.winning_team: str | None = None
        if self.grid is not None:
            for ent in self.entities:
                self.grid.place(ent.id, ent.position)

    # --- queries -------------------------------------------------------------

    @property
    def is_finished(self) -> bool:
        return self._finished

    @property
    def event_log(self) -> list[CombatEvent]:
        return self.event_bus.events

    @property
    def current_actor(self) -> Entity | None:
        if not self.initiative_order or self._finished:
            return None
        if not any(e.is_alive for e in self.initiative_order):
            return None
        return self.initiative_order[self.turn_index % len(self.initiative_order)]

    def initiative_tracker(self) -> list[Entity]:
        """
        Read-only initiative queue for UI.

        Alive combatants first (in rolled order); permanently dead appended last
        so the tracker can dim them without dropping history mid-fight.
        """
        if not self.initiative_order:
            return []
        alive = [e for e in self.initiative_order if e.is_alive]
        dead = [e for e in self.initiative_order if e.is_permanently_dead]
        return alive + dead

    def teams_alive(self) -> dict[str, list[Entity]]:
        result: dict[str, list[Entity]] = {}
        for ent in living(self.entities):
            result.setdefault(ent.team, []).append(ent)
        return result

    def enemies_of(self, actor: Entity) -> list[Entity]:
        """Prefer active (conscious) foes; only target downed if none remain."""
        foes = [e for e in self.entities if e.team != actor.team and e.is_alive]
        active = [e for e in foes if e.is_active_in_combat]
        return active if active else foes

    # --- lifecycle -----------------------------------------------------------

    def start(self) -> None:
        """Roll initiative and begin round 1."""
        if self._started:
            return
        self._started = True
        for ent in self.entities:
            ensure_tactical_actions(ent)
            ent.reaction_available = True
            ent.is_disengaged = False
        teams: dict[str, list[str]] = {}
        for ent in self.entities:
            teams.setdefault(ent.team, []).append(ent.name)
        self.event_bus.emit(ev.combat_started(teams=teams))

        scored: list[tuple[int, int, Entity]] = []
        for ent in self.entities:
            roll = self.dice.roll_d20(ent.stats.dex_mod)
            ent.initiative = roll.total
            self.event_bus.emit(
                ev.initiative_rolled(
                    entity_id=ent.id,
                    entity_name=ent.name,
                    total=roll.total,
                    dex_mod=ent.stats.dex_mod,
                    d20=roll.d20_raw or 0,
                )
            )
            scored.append((roll.total, ent.stats.dexterity, ent))
        scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
        self.initiative_order = [t[2] for t in scored]

        self.round_number = 1
        self.turn_index = 0
        self.event_bus.emit(ev.round_started(round_number=self.round_number))
        self._seek_living_turn(emit_round=False)
        self._begin_turn(self.current_actor)

    def _seek_living_turn(self, *, emit_round: bool) -> None:
        """Advance turn_index until a living entity (wrapping rounds as needed)."""
        n = len(self.initiative_order)
        if n == 0:
            return
        checked = 0
        while checked < n + 1:
            actor = self.initiative_order[self.turn_index % n]
            if actor.is_alive:
                return
            self.turn_index += 1
            checked += 1
            if self.turn_index % n == 0:
                self.round_number += 1
                if emit_round:
                    if self.round_number > self.max_rounds:
                        self._finish(None)
                        return
                    self.event_bus.emit(ev.round_started(round_number=self.round_number))
                    emit_round = True

    def _begin_turn(self, actor: Entity | None) -> None:
        if actor is None or not actor.is_alive:
            return
        # Reaction + tactical flags refresh at the start of this creature's turn.
        actor.reaction_available = True
        actor.is_disengaged = False
        if actor.has_condition(Condition.DODGING):
            actor.remove_condition(Condition.DODGING)
            self.event_bus.emit(
                ev.condition_expired(
                    target_id=actor.id,
                    target_name=actor.name,
                    condition=Condition.DODGING.value,
                )
            )
        actor.resources.reset(actor.speed)
        actor.tick_cooldowns()
        self.event_bus.emit(
            ev.turn_started(
                round_number=self.round_number,
                entity_id=actor.id,
                entity_name=actor.name,
            )
        )
        # Death saving throw at start of unconscious turn
        if (
            actor.uses_death_saves
            and actor.has_condition(Condition.UNCONSCIOUS)
            and not actor.is_stabilized
            and not actor.is_permanently_dead
        ):
            self._roll_death_save(actor)
            if self._finished:
                return
        if not actor.can_act():
            if actor.has_condition(Condition.UNCONSCIOUS):
                reason = "без сознания" if not actor.is_stabilized else "стабилизирован (без сознания)"
            else:
                reason = "оглушён / недееспособен"
            self.event_bus.emit(
                ev.turn_skipped(entity_id=actor.id, entity_name=actor.name, reason=reason)
            )

    def end_turn(self) -> None:
        """End the current actor's turn and advance the initiative cursor."""
        if self._finished or not self._started:
            return
        actor = self.current_actor
        if actor is not None and actor.is_alive:
            for cond in actor.tick_conditions_end_of_turn():
                self.event_bus.emit(
                    ev.condition_expired(
                        target_id=actor.id,
                        target_name=actor.name,
                        condition=cond.value,
                    )
                )

        if self._check_finished():
            return

        n = len(self.initiative_order)
        prev = self.turn_index
        self.turn_index += 1
        wrapped = self.turn_index % n == 0
        if wrapped:
            self.round_number += 1
            if self.round_number > self.max_rounds:
                self._finish(None)
                return
            self.event_bus.emit(ev.round_started(round_number=self.round_number))

        self._seek_living_turn(emit_round=False)
        if self._finished:
            return
        # If everyone died while seeking
        if not any(e.is_alive for e in self.initiative_order):
            self._finish(None)
            return
        self._begin_turn(self.current_actor)

    def advance(self) -> None:
        """End turn; auto-skip actors that cannot act."""
        self.end_turn()
        guard = 0
        while (
            not self._finished
            and self.current_actor is not None
            and self.current_actor.is_alive
            and not self.current_actor.can_act()
            and guard < len(self.entities) + 2
        ):
            self.end_turn()
            guard += 1

    # --- movement ------------------------------------------------------------

    def move_entity(self, actor: Entity, target_pos: Pos) -> list[Pos]:
        """
        Move ``actor`` along the shortest path toward ``target_pos``.

        Steps cell-by-cell so opportunity attacks can interrupt mid-path.
        Returns the path taken (inclusive). Raises ``MovementError`` on failure.
        """
        if self.grid is None:
            raise MovementError("Бой без сетки — движение недоступно")
        if self._finished or not self._started:
            raise MovementError("Бой не активен")
        if actor is not self.current_actor:
            raise MovementError("Сейчас не ход этого существа")
        if not actor.is_alive:
            raise MovementError("Существо мертво")
        if not self.grid.is_in_bounds(target_pos):
            raise MovementError(f"Клетка {target_pos} вне поля")
        if not self.grid.is_walkable(target_pos, ignore_id=actor.id):
            raise MovementError(f"Клетка {target_pos} непроходима или занята")

        start = actor.position
        path = self.grid.find_path(start, target_pos, mover_id=actor.id)
        if not path:
            raise MovementError(f"Нет пути от {start} к {target_pos}")
        cost = BattleGrid.path_cost(path)
        if cost > actor.resources.movement:
            raise MovementError(
                f"Не хватает движения: нужно {cost}, есть {actor.resources.movement}"
            )
        if cost == 0:
            return path

        taken: list[Pos] = [path[0]]
        spent = 0
        for i in range(1, len(path)):
            leaving = path[i - 1]
            nxt = path[i]
            if not actor.is_disengaged:
                self._resolve_opportunity_attacks(actor, leaving)
                if not actor.is_active_in_combat or self._finished:
                    actor.resources.movement = max(0, actor.resources.movement - spent)
                    if spent > 0 or taken[-1] != start:
                        self.event_bus.emit(
                            ev.entity_moved(
                                entity_id=actor.id,
                                entity_name=actor.name,
                                from_pos=start,
                                to_pos=actor.position,
                                path=taken,
                                movement_spent=spent,
                            )
                        )
                    self._check_finished()
                    return taken
            actor.position = nxt
            self.grid.place(actor.id, nxt)
            taken.append(nxt)
            spent += 1

        actor.resources.movement -= spent
        self.event_bus.emit(
            ev.entity_moved(
                entity_id=actor.id,
                entity_name=actor.name,
                from_pos=start,
                to_pos=actor.position,
                path=taken,
                movement_spent=spent,
            )
        )
        self._check_finished()
        return taken

    def _enemies_threatening(self, cell: Pos, mover: Entity) -> list[Entity]:
        """Living active foes adjacent (Chebyshev 1) who can spend a reaction."""
        foes: list[Entity] = []
        for ent in self.entities:
            if ent.id == mover.id or ent.team == mover.team:
                continue
            if not ent.is_active_in_combat or not ent.can_act():
                continue
            if not ent.reaction_available:
                continue
            if chebyshev(ent.position, cell) != 1:
                continue
            foes.append(ent)
        return foes

    def _resolve_opportunity_attacks(self, mover: Entity, leaving_cell: Pos) -> None:
        """Trigger melee OAs from foes who threaten ``leaving_cell``."""
        for attacker in self._enemies_threatening(leaving_cell, mover):
            if not mover.is_active_in_combat or self._finished:
                break
            if not attacker.reaction_available:
                continue
            attacker.reaction_available = False
            self.event_bus.emit(
                ev.opportunity_attack_triggered(
                    attacker_id=attacker.id,
                    attacker_name=attacker.name,
                    target_id=mover.id,
                    target_name=mover.name,
                    cell=leaving_cell,
                )
            )
            melee = basic_melee_action(attacker)
            self._resolve_attack(attacker, melee, mover)

    def approach_target(
        self,
        actor: Entity,
        target: Entity,
        *,
        desired_range: int = 1,
    ) -> list[Pos]:
        """
        Spend remaining movement to get within ``desired_range`` of ``target``.

        Picks the closest reachable cell in range (greedy toward target).
        Returns the path taken (may be empty / single cell).
        """
        if self.grid is None:
            return [actor.position]
        dist = self.grid.get_distance(actor.position, target.position)
        if dist <= desired_range:
            return [actor.position]

        budget = actor.resources.movement
        if budget <= 0:
            return [actor.position]

        # Candidate cells within desired_range of target, sorted by distance from actor
        candidates: list[Pos] = []
        tx, ty = target.position
        for x in range(max(0, tx - desired_range), min(self.grid.width, tx + desired_range + 1)):
            for y in range(max(0, ty - desired_range), min(self.grid.height, ty + desired_range + 1)):
                pos = (x, y)
                if self.grid.get_distance(pos, target.position) > desired_range:
                    continue
                if not self.grid.is_walkable(pos, ignore_id=actor.id) and pos != actor.position:
                    continue
                candidates.append(pos)
        candidates.sort(key=lambda p: self.grid.get_distance(actor.position, p))

        best_path: list[Pos] = []
        for dest in candidates:
            path = self.grid.find_path(actor.position, dest, mover_id=actor.id)
            if not path:
                continue
            cost = BattleGrid.path_cost(path)
            if cost == 0:
                return path
            if cost <= budget:
                return self.move_entity(actor, dest)
            # Truncate path to remaining movement
            if len(path) > 1:
                truncated = path[: budget + 1]
                step_to = truncated[-1]
                if step_to != actor.position:
                    try:
                        return self.move_entity(actor, step_to)
                    except MovementError:
                        continue
            best_path = path
        # Fallback: step along path toward target even if not in range
        direct = self.grid.find_path(actor.position, target.position, mover_id=actor.id)
        # Cannot path onto occupied target — path to adjacent instead
        if not direct:
            for dx, dy in (
                (-1, 0),
                (1, 0),
                (0, -1),
                (0, 1),
                (-1, -1),
                (-1, 1),
                (1, -1),
                (1, 1),
            ):
                adj = (target.position[0] + dx, target.position[1] + dy)
                if self.grid.is_walkable(adj, ignore_id=actor.id):
                    direct = self.grid.find_path(actor.position, adj, mover_id=actor.id)
                    if direct:
                        break
        if direct and len(direct) > 1:
            step_to = direct[min(budget, len(direct) - 1)]
            if step_to != actor.position:
                try:
                    return self.move_entity(actor, step_to)
                except MovementError:
                    pass
        return best_path or [actor.position]

    # --- actions -------------------------------------------------------------

    def execute_action(
        self,
        actor: Entity,
        action: Action,
        target: Entity | None = None,
        target_pos: Pos | None = None,
    ) -> bool:
        """
        Spend the action resource, resolve attack/damage/AOE, emit events.

        For AOE (``action.aoe_radius > 0``), pass ``target_pos`` (or derive from
        ``target.position``). Returns True if resolved, False if rejected.
        Raises ``OutOfRangeError`` when a grid is active and the aim is too far.
        """
        if self._finished or not self._started:
            self.event_bus.emit(ev.action_failed(actor_name=actor.name, reason="бой не активен"))
            return False
        if actor is not self.current_actor:
            self.event_bus.emit(
                ev.action_failed(actor_name=actor.name, reason="сейчас не ваш ход")
            )
            return False
        if not actor.can_act():
            self.event_bus.emit(
                ev.action_failed(actor_name=actor.name, reason="не может действовать")
            )
            return False
        if not actor.resources.can_spend(action.action_type):
            self.event_bus.emit(
                ev.action_failed(
                    actor_name=actor.name,
                    reason=f"нет ресурса {action.action_type.value}",
                )
            )
            return False
        if not actor.cooldown_ready(action):
            self.event_bus.emit(
                ev.action_failed(actor_name=actor.name, reason=f"кулдаун «{action.name}»")
            )
            return False

        is_tactical = (
            action.has_tag("dash")
            or action.has_tag("disengage")
            or action.has_tag("dodge")
        )
        is_heal = (
            (not action.is_attack)
            and action.damage_type is DamageType.NONE
            and not is_tactical
        )
        is_self_heal = is_heal and (
            action.has_tag("second_wind") or action.range_cells == 0
        )

        # --- AOE (save-based) ------------------------------------------------
        if action.is_aoe and action.save_ability is not None:
            origin = target_pos
            if origin is None and target is not None:
                origin = target.position
            if origin is None:
                self.event_bus.emit(
                    ev.action_failed(actor_name=actor.name, reason="нет целевой клетки AOE")
                )
                return False
            if self.grid is not None:
                dist = self.grid.get_distance(actor.position, origin)
                if dist > action.range_cells:
                    self.event_bus.emit(
                        ev.action_failed(
                            actor_name=actor.name,
                            reason=f"цель вне досягаемости ({dist} > {action.range_cells})",
                        )
                    )
                    raise OutOfRangeError(
                        f"{actor.name}: клетка {origin} на расстоянии {dist} "
                        f"(нужно ≤ {action.range_cells})"
                    )
            actor.resources.spend(action.action_type)
            actor.start_cooldown(action)
            return self._resolve_aoe(actor, action, origin)

        if action.is_attack or (is_heal and not is_self_heal):
            if target is None or not target.is_alive:
                self.event_bus.emit(
                    ev.action_failed(actor_name=actor.name, reason="нет живой цели")
                )
                return False
            if action.is_attack and target.team == actor.team:
                self.event_bus.emit(
                    ev.action_failed(actor_name=actor.name, reason="нельзя атаковать союзника")
                )
                return False
            if is_heal and target.team != actor.team:
                self.event_bus.emit(
                    ev.action_failed(actor_name=actor.name, reason="лечение только союзников")
                )
                return False
            if self.grid is not None:
                dist = self.grid.get_distance(actor.position, target.position)
                if dist > action.range_cells:
                    self.event_bus.emit(
                        ev.action_failed(
                            actor_name=actor.name,
                            reason=f"цель вне досягаемости ({dist} > {action.range_cells})",
                        )
                    )
                    raise OutOfRangeError(
                        f"{actor.name}: цель {target.name} на расстоянии {dist} "
                        f"(нужно ≤ {action.range_cells})"
                    )

        actor.resources.spend(action.action_type)
        actor.start_cooldown(action)

        if is_tactical:
            return self._resolve_tactical(actor, action)

        if not action.is_attack:
            apply_to = actor if is_self_heal else (target or actor)
            if is_heal:
                formula = action.damage_formula
                if action.has_tag("second_wind"):
                    formula = f"1d10+{max(1, int(actor.level))}"
                roll = self.dice.roll(formula)
                amount = apply_to.heal(roll.total)
                if amount > 0:
                    self._revive_from_heal(apply_to)
                self.event_bus.emit(
                    ev.healed(
                        source_id=actor.id,
                        source_name=actor.name,
                        target_id=apply_to.id,
                        target_name=apply_to.name,
                        amount=amount,
                        formula=formula,
                        target_hp=apply_to.hp or 0,
                    )
                )
            if action.apply_condition:
                apply_to.add_condition(action.apply_condition, action.condition_duration_turns)
                self.event_bus.emit(
                    ev.condition_applied(
                        target_id=apply_to.id,
                        target_name=apply_to.name,
                        condition=action.apply_condition.value,
                        duration_turns=action.condition_duration_turns,
                        source_name=actor.name,
                    )
                )
            self._check_finished()
            return True

        assert target is not None
        return self._resolve_attack(actor, action, target)

    def _resolve_tactical(self, actor: Entity, action: Action) -> bool:
        """Dash / Disengage / Dodge (action economy already spent)."""
        if action.has_tag("dash"):
            gain = int(actor.speed)
            actor.resources.movement += gain
            self.event_bus.emit(
                ev.tactical_action_used(
                    actor_id=actor.id,
                    actor_name=actor.name,
                    action_name=action.name,
                    tag="dash",
                    detail=f"+{gain} кл. движения (сейчас {actor.resources.movement})",
                )
            )
            return True
        if action.has_tag("disengage"):
            actor.is_disengaged = True
            self.event_bus.emit(
                ev.tactical_action_used(
                    actor_id=actor.id,
                    actor_name=actor.name,
                    action_name=action.name,
                    tag="disengage",
                    detail="без атак по возможности до следующего хода",
                )
            )
            return True
        if action.has_tag("dodge"):
            actor.add_condition(Condition.DODGING, -1)
            self.event_bus.emit(
                ev.condition_applied(
                    target_id=actor.id,
                    target_name=actor.name,
                    condition=Condition.DODGING.value,
                    duration_turns=-1,
                    source_name=actor.name,
                )
            )
            self.event_bus.emit(
                ev.tactical_action_used(
                    actor_id=actor.id,
                    actor_name=actor.name,
                    action_name=action.name,
                    tag="dodge",
                    detail="атаки по вам с помехой",
                )
            )
            return True
        self.event_bus.emit(
            ev.action_failed(actor_name=actor.name, reason="неизвестное тактическое действие")
        )
        return False

    def _entities_in_aoe(self, origin: Pos, radius: int, *, exclude_team: str | None = None) -> list[Entity]:
        hits: list[Entity] = []
        for ent in living(self.entities):
            if exclude_team is not None and ent.team == exclude_team:
                continue
            if self.grid is not None:
                dist = self.grid.get_distance(origin, ent.position)
            else:
                from combat_engine.grid import chebyshev

                dist = chebyshev(origin, ent.position)
            if dist <= radius:
                hits.append(ent)
        return hits

    def _roll_saving_throw(
        self,
        target: Entity,
        ability,
        dc: int,
        *,
        source_name: str,
        action_name: str,
    ) -> bool:
        mod = target.stats.mod_for(ability)
        roll = self.dice.roll_d20(mod)
        success = (roll.total >= dc) and not roll.is_fumble
        if roll.is_crit:
            success = True
        self.event_bus.emit(
            ev.saving_throw_rolled(
                target_id=target.id,
                target_name=target.name,
                ability=ability.value,
                d20=roll.d20_raw or 0,
                modifier=mod,
                total=roll.total,
                dc=dc,
                success=success,
                source_name=source_name,
                action_name=action_name,
            )
        )
        return success

    def _resolve_aoe(self, actor: Entity, action: Action, origin: Pos) -> bool:
        assert action.save_ability is not None
        dc = action.resolve_save_dc(actor)
        # Damaging AOE hits enemies; if damage is none, affect all in zone
        exclude = actor.team if action.damage_type is not DamageType.NONE else None
        victims = self._entities_in_aoe(origin, action.aoe_radius, exclude_team=exclude)
        self.event_bus.emit(
            ev.aoe_resolved(
                source_id=actor.id,
                source_name=actor.name,
                action_name=action.name,
                origin=origin,
                radius=action.aoe_radius,
                target_ids=[v.id for v in victims],
            )
        )
        for victim in list(victims):
            if not victim.is_alive:
                continue
            saved = self._roll_saving_throw(
                victim,
                action.save_ability,
                dc,
                source_name=actor.name,
                action_name=action.name,
            )
            if action.damage_type is DamageType.NONE:
                continue
            dmg = self.dice.roll(action.damage_formula)
            amount = dmg.total
            if saved and action.half_damage_on_save:
                amount = amount // 2
            elif saved and not action.half_damage_on_save:
                amount = 0
            self._deal_damage(
                victim,
                amount,
                critical=False,
                source=actor,
                damage_type=action.damage_type.value,
                formula=action.damage_formula
                + (" (½)" if saved and action.half_damage_on_save else ""),
                faces=list(dmg.faces),
            )
            if action.apply_condition and victim.is_alive and not saved and not victim.has_condition(
                Condition.UNCONSCIOUS
            ):
                victim.add_condition(action.apply_condition, action.condition_duration_turns)
                self.event_bus.emit(
                    ev.condition_applied(
                        target_id=victim.id,
                        target_name=victim.name,
                        condition=action.apply_condition.value,
                        duration_turns=action.condition_duration_turns,
                        source_name=actor.name,
                    )
                )
        self._check_finished()
        return True

    def _ally_adjacent_to(self, actor: Entity, target: Entity) -> bool:
        for other in living(self.entities):
            if other.id == actor.id or other.team != actor.team:
                continue
            if self.grid is not None:
                dist = self.grid.get_distance(other.position, target.position)
            else:
                from combat_engine.grid import chebyshev

                dist = chebyshev(other.position, target.position)
            if dist <= 1:
                return True
        return False

    @staticmethod
    def sneak_attack_formula(level: int) -> str:
        dice = 1 + max(0, (int(level) - 1) // 2)
        return f"{dice}d6"

    def _weapon_allows_sneak(self, action: Action) -> bool:
        if action.has_tag("sneak_attack_weapon") or action.has_tag("finesse") or action.has_tag("light"):
            return True
        if action.has_tag("ranged"):
            return True
        # Heuristic for legacy dagger/shortbow/shortsword without tags
        name = action.name.lower()
        return any(k in name for k in ("кинжал", "лук", "короткий меч", "рапира"))

    def _resolve_attack(self, actor: Entity, action: Action, target: Entity) -> bool:
        adv, dis = actor.attack_roll_mode_counts()
        # Melee vs prone / unconscious → advantage
        if target.has_condition(Condition.PRONE) or target.has_condition(Condition.UNCONSCIOUS):
            adv += 1
        # Dodge → disadvantage on attacks against the dodging creature
        if target.has_condition(Condition.DODGING):
            dis += 1
        mode = self.dice.resolve_mode(adv, dis)
        bonus = action.attack_bonus(actor)
        roll = self.dice.roll_d20(bonus, mode=mode)

        cover_bonus = 0
        if self.grid is not None and action.range_cells > 1:
            cover_bonus = self.grid.get_cover_bonus(actor.position, target.position)
        effective_ac = target.ac + cover_bonus

        # Natural 1 always misses; natural 20 always hits (and crits)
        is_fumble = roll.is_fumble
        is_crit = roll.is_crit
        if is_fumble:
            hit = False
        elif is_crit:
            hit = True
        else:
            hit = roll.total >= effective_ac

        self.event_bus.emit(
            ev.attack_rolled(
                attacker_id=actor.id,
                attacker_name=actor.name,
                target_id=target.id,
                target_name=target.name,
                action_name=action.name,
                d20=roll.d20_raw or 0,
                bonus=bonus,
                total=roll.total,
                ac=effective_ac,
                hit=hit,
                is_crit=is_crit and hit,
                is_fumble=is_fumble,
                mode=mode.value,
                faces=list(roll.all_d20 or roll.faces),
                cover_bonus=cover_bonus,
            )
        )

        if not hit:
            self._check_finished()
            return True

        dmg = self.dice.roll(action.damage_formula, critical=is_crit)
        self._deal_damage(
            target,
            dmg.total,
            critical=is_crit,
            source=actor,
            damage_type=action.damage_type.value,
            formula=action.damage_formula,
            faces=list(dmg.faces),
        )

        # Sneak Attack (rogue) — only if target still active or downed but alive
        if (
            actor.has_trait("sneak_attack")
            and self._weapon_allows_sneak(action)
            and target.is_alive
            and not target.is_permanently_dead
        ):
            has_adv = mode is RollMode.ADVANTAGE
            ally_near = self._ally_adjacent_to(actor, target)
            if has_adv or ally_near:
                formula = self.sneak_attack_formula(actor.level)
                sneak = self.dice.roll(formula, critical=is_crit)
                reason = "преимущество" if has_adv else "союзник рядом"
                sneak_dealt = self._deal_damage(
                    target,
                    sneak.total,
                    critical=is_crit,
                    source=actor,
                    damage_type=action.damage_type.value,
                    formula=f"sneak {formula}",
                    faces=list(sneak.faces),
                )
                self.event_bus.emit(
                    ev.sneak_attack_applied(
                        attacker_id=actor.id,
                        attacker_name=actor.name,
                        target_id=target.id,
                        target_name=target.name,
                        amount=sneak_dealt if sneak_dealt > 0 else sneak.total,
                        formula=formula,
                        reason=reason,
                    )
                )

        if (
            action.apply_condition
            and target.is_alive
            and not target.has_condition(Condition.UNCONSCIOUS)
        ):
            target.add_condition(action.apply_condition, action.condition_duration_turns)
            self.event_bus.emit(
                ev.condition_applied(
                    target_id=target.id,
                    target_name=target.name,
                    condition=action.apply_condition.value,
                    duration_turns=action.condition_duration_turns,
                    source_name=actor.name,
                )
            )

        self._check_finished()
        return True

    # --- death saves ---------------------------------------------------------

    def _deal_damage(
        self,
        target: Entity,
        amount: int,
        *,
        critical: bool = False,
        source: Entity | None = None,
        damage_type: str = "",
        formula: str = "",
        faces: list[int] | None = None,
    ) -> int:
        """Apply HP damage or death-save failures; emit DamageDealt / death events."""
        if amount <= 0 or target.is_permanently_dead:
            return 0

        # Already down: damage → death save failures
        if (
            target.uses_death_saves
            and target.has_condition(Condition.UNCONSCIOUS)
            and (target.hp or 0) <= 0
        ):
            fails = 2 if critical else 1
            target.death_save_failures = min(3, target.death_save_failures + fails)
            self.event_bus.emit(
                ev.damage_dealt(
                    source_id=source.id if source else "",
                    source_name=source.name if source else "?",
                    target_id=target.id,
                    target_name=target.name,
                    amount=0,
                    damage_type=damage_type or "none",
                    formula=f"death-save fail +{fails}",
                    faces=list(faces or []),
                    critical=critical,
                    target_hp=0,
                )
            )
            if target.death_save_failures >= 3:
                self._kill_entity(target)
            self._check_finished()
            return 0

        dealt = target.apply_damage(amount)
        if source is not None:
            self.event_bus.emit(
                ev.damage_dealt(
                    source_id=source.id,
                    source_name=source.name,
                    target_id=target.id,
                    target_name=target.name,
                    amount=dealt,
                    damage_type=damage_type,
                    formula=formula,
                    faces=list(faces or []),
                    critical=critical,
                    target_hp=target.hp or 0,
                )
            )
        if (target.hp or 0) <= 0:
            self._handle_zero_hp(target)
        self._check_finished()
        return dealt

    def _handle_zero_hp(self, target: Entity) -> None:
        if target.is_permanently_dead:
            return
        if target.uses_death_saves:
            if target.has_condition(Condition.UNCONSCIOUS):
                return
            target.hp = 0
            target.reset_death_saves()
            target.add_condition(Condition.UNCONSCIOUS, -1)
            target.add_condition(Condition.PRONE, -1)
            self.event_bus.emit(
                ev.entity_downed(entity_id=target.id, entity_name=target.name, team=target.team)
            )
            return
        self._kill_entity(target)

    def _kill_entity(self, target: Entity) -> None:
        if target.is_permanently_dead:
            return
        target.is_permanently_dead = True
        target.hp = 0
        target.remove_condition(Condition.UNCONSCIOUS)
        # Keep death_save_* counters for UI/log; clear only on revive/heal
        self.event_bus.emit(
            ev.entity_died(entity_id=target.id, entity_name=target.name, team=target.team)
        )
        if self.grid is not None:
            self.grid.clear(target.id)

    def _roll_death_save(self, actor: Entity) -> None:
        roll = self.dice.roll_d20(0)
        face = roll.d20_raw or 0
        revived = False
        dead = False

        if face == 20:
            actor.hp = 1
            actor.remove_condition(Condition.UNCONSCIOUS)
            actor.remove_condition(Condition.PRONE)
            actor.reset_death_saves()
            revived = True
            # Full resources already reset at turn start — can act this turn
        elif face == 1:
            actor.death_save_failures = min(3, actor.death_save_failures + 2)
        elif face >= 10:
            actor.death_save_successes = min(3, actor.death_save_successes + 1)
        else:
            actor.death_save_failures = min(3, actor.death_save_failures + 1)

        if not revived and actor.death_save_failures >= 3:
            dead = True
            self._kill_entity(actor)
        elif not revived and actor.death_save_successes >= 3:
            actor.is_stabilized = True

        self.event_bus.emit(
            ev.death_save_rolled(
                entity_id=actor.id,
                entity_name=actor.name,
                roll=face,
                successes=actor.death_save_successes,
                failures=actor.death_save_failures,
                is_stabilized=actor.is_stabilized,
                is_dead=dead,
                revived_with_1hp=revived,
            )
        )
        self._check_finished()

    def _revive_from_heal(self, target: Entity) -> None:
        if not target.has_condition(Condition.UNCONSCIOUS):
            return
        target.remove_condition(Condition.UNCONSCIOUS)
        target.remove_condition(Condition.PRONE)
        target.reset_death_saves()

    # --- finish --------------------------------------------------------------

    def _check_finished(self) -> bool:
        # Win by eliminating all *active* combatants on opposing teams (TPK if all PCs down)
        active_teams = {e.team for e in active_combatants(self.entities)}
        if len(active_teams) <= 1:
            winner = next(iter(active_teams), None)
            self._finish(winner)
            return True
        return False

    def _finish(self, winning_team: str | None) -> None:
        if self._finished:
            return
        self._finished = True
        self.winning_team = winning_team
        self.event_bus.emit(
            ev.combat_ended(winning_team=winning_team, rounds=self.round_number)
        )

    def result(self) -> CombatResult:
        return CombatResult(
            winning_team=self.winning_team,
            rounds=self.round_number,
            events=self.event_log,
        )

    # --- AI helper (optional convenience for demos) --------------------------

    def auto_act(self, actor: Entity | None = None) -> bool:
        """
        Tactical AI turn (cover-aware targeting lives in combat resolution).

        Delegates to ``combat_engine.ai.take_turn`` — no pygame.
        """
        from combat_engine.ai import take_turn

        return take_turn(self, actor)

    def run_to_completion(self, *, max_steps: int = 500) -> CombatResult:
        """Run a fully automated fight (demo / tests)."""
        if not self._started:
            self.start()
        steps = 0
        while not self._finished and steps < max_steps:
            actor = self.current_actor
            if actor and actor.can_act():
                self.auto_act(actor)
            self.advance()
            steps += 1
        if not self._finished:
            self._finish(None)
        return self.result()
