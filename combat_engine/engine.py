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
from combat_engine.grid import BattleGrid, Pos
from combat_engine.models import (
    Action,
    ActionType,
    Condition,
    DamageType,
    Entity,
    living,
)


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

    def teams_alive(self) -> dict[str, list[Entity]]:
        result: dict[str, list[Entity]] = {}
        for ent in living(self.entities):
            result.setdefault(ent.team, []).append(ent)
        return result

    def enemies_of(self, actor: Entity) -> list[Entity]:
        return [e for e in living(self.entities) if e.team != actor.team]

    # --- lifecycle -----------------------------------------------------------

    def start(self) -> None:
        """Roll initiative and begin round 1."""
        if self._started:
            return
        self._started = True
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
        actor.resources.reset(actor.speed)
        actor.tick_cooldowns()
        self.event_bus.emit(
            ev.turn_started(
                round_number=self.round_number,
                entity_id=actor.id,
                entity_name=actor.name,
            )
        )
        if not actor.can_act():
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

        actor.resources.movement -= cost
        actor.position = target_pos
        self.grid.place(actor.id, target_pos)
        self.event_bus.emit(
            ev.entity_moved(
                entity_id=actor.id,
                entity_name=actor.name,
                from_pos=start,
                to_pos=target_pos,
                path=path,
                movement_spent=cost,
            )
        )
        return path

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
    ) -> bool:
        """
        Spend the action resource, resolve attack/damage, emit events.

        Returns True if the action was resolved (hit or miss), False if rejected.
        Raises ``OutOfRangeError`` when a grid is active and the target is too far.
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
        is_heal = (not action.is_attack) and action.damage_type is DamageType.NONE

        if action.is_attack or is_heal:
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

        if not action.is_attack:
            apply_to = target or actor
            if is_heal:
                assert target is not None
                roll = self.dice.roll(action.damage_formula)
                amount = apply_to.heal(roll.total)
                self.event_bus.emit(
                    ev.healed(
                        source_id=actor.id,
                        source_name=actor.name,
                        target_id=apply_to.id,
                        target_name=apply_to.name,
                        amount=amount,
                        formula=action.damage_formula,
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
    def _resolve_attack(self, actor: Entity, action: Action, target: Entity) -> bool:
        adv, dis = actor.attack_roll_mode_counts()
        # Melee vs prone target → advantage (SRD: attack rolls against prone)
        if target.has_condition(Condition.PRONE):
            adv += 1
        mode = self.dice.resolve_mode(adv, dis)
        bonus = action.attack_bonus(actor)
        roll = self.dice.roll_d20(bonus, mode=mode)

        # Natural 1 always misses; natural 20 always hits (and crits)
        is_fumble = roll.is_fumble
        is_crit = roll.is_crit
        if is_fumble:
            hit = False
        elif is_crit:
            hit = True
        else:
            hit = roll.total >= target.ac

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
                ac=target.ac,
                hit=hit,
                is_crit=is_crit and hit,
                is_fumble=is_fumble,
                mode=mode.value,
                faces=list(roll.all_d20 or roll.faces),
            )
        )

        if not hit:
            self._check_finished()
            return True

        dmg = self.dice.roll(action.damage_formula, critical=is_crit)
        dealt = target.apply_damage(dmg.total)
        self.event_bus.emit(
            ev.damage_dealt(
                source_id=actor.id,
                source_name=actor.name,
                target_id=target.id,
                target_name=target.name,
                amount=dealt,
                damage_type=action.damage_type.value,
                formula=action.damage_formula,
                faces=list(dmg.faces),
                critical=is_crit,
                target_hp=target.hp or 0,
            )
        )

        if action.apply_condition and target.is_alive:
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

        if not target.is_alive:
            self.event_bus.emit(
                ev.entity_died(entity_id=target.id, entity_name=target.name, team=target.team)
            )
            if self.grid is not None:
                self.grid.clear(target.id)

        self._check_finished()
        return True

    # --- finish --------------------------------------------------------------

    def _check_finished(self) -> bool:
        alive_teams = {e.team for e in living(self.entities)}
        if len(alive_teams) <= 1:
            winner = next(iter(alive_teams), None)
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
        Simple AI: pick a living enemy and an attack; move into range if grid is set.
        Returns whether an action was executed.
        """
        actor = actor or self.current_actor
        if actor is None or not actor.can_act() or self._finished:
            return False
        enemies = self.enemies_of(actor)
        if not enemies:
            return False
        # Prefer nearest enemy when grid is active
        if self.grid is not None:
            enemies.sort(key=lambda e: self.grid.get_distance(actor.position, e.position))
        target = enemies[0]

        actions = [a for a in actor.actions if a.is_attack and actor.cooldown_ready(a)]
        if not actions:
            return False
        # Prefer longest range, then ACTION over BONUS
        actions.sort(
            key=lambda a: (
                a.range_cells,
                1 if a.action_type is ActionType.ACTION else 0,
            ),
            reverse=True,
        )
        action = actions[0]
        if self.grid is not None:
            dist = self.grid.get_distance(actor.position, target.position)
            if dist > action.range_cells:
                self.approach_target(actor, target, desired_range=action.range_cells)
            dist = self.grid.get_distance(actor.position, target.position)
            if dist > action.range_cells:
                return False
        if not actor.resources.can_spend(action.action_type):
            return False
        try:
            return self.execute_action(actor, action, target)
        except OutOfRangeError:
            return False

    def run_to_completion(self, *, max_steps: int = 500) -> CombatResult:
        """Run a fully automated fight (demo / tests)."""
        if not self._started:
            self.start()
        steps = 0
        while not self._finished and steps < max_steps:
            actor = self.current_actor
            if actor and actor.can_act():
                self.auto_act(actor)
                if actor.resources.bonus_action and not self._finished:
                    for action in actor.actions:
                        if (
                            action.action_type is ActionType.BONUS_ACTION
                            and actor.cooldown_ready(action)
                            and action.is_attack
                        ):
                            enemies = self.enemies_of(actor)
                            if not enemies:
                                break
                            if self.grid is not None:
                                enemies.sort(
                                    key=lambda e: self.grid.get_distance(
                                        actor.position, e.position
                                    )
                                )
                                if (
                                    self.grid.get_distance(actor.position, enemies[0].position)
                                    > action.range_cells
                                ):
                                    break
                            try:
                                self.execute_action(actor, action, enemies[0])
                            except OutOfRangeError:
                                pass
                            break
            self.advance()
            steps += 1
        if not self._finished:
            self._finish(None)
        return self.result()
