"""
Tactical combat AI (no UI / pygame).

Used by ``CombatEngine.auto_act``, ``demo.py``, and ``ui_pygame`` enemy turns.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from combat_engine.grid import Pos, chebyshev
from combat_engine.models import Action, ActionType, Condition, DamageType, Entity

if TYPE_CHECKING:
    from combat_engine.engine import CombatEngine


def _dist(engine: "CombatEngine", a: Entity, b: Entity) -> int:
    if engine.grid is not None:
        return engine.grid.get_distance(a.position, b.position)
    return chebyshev(a.position, b.position)


def pick_targets(engine: "CombatEngine", actor: Entity) -> list[Entity]:
    """
    Prefer conscious foes; ignore UNCONSCIOUS while any active enemy remains.

    Sort by current HP (asc), then distance (asc).
    """
    foes = engine.enemies_of(actor)
    if not foes:
        return []
    active = [e for e in foes if e.is_active_in_combat]
    pool = active if active else foes
    pool.sort(key=lambda e: ((e.hp or 0), _dist(engine, actor, e)))
    return pool


def _action_ready(actor: Entity, action: Action) -> bool:
    return actor.cooldown_ready(action) and actor.resources.can_spend(action.action_type)


def _find_tagged(actor: Entity, tag: str) -> Action | None:
    for action in actor.actions:
        if action.has_tag(tag) and _action_ready(actor, action):
            return action
    return None


def _attack_actions(actor: Entity) -> list[Action]:
    return [
        a
        for a in actor.actions
        if a.is_attack and not a.is_aoe and actor.cooldown_ready(a)
    ]


def _aoe_actions(actor: Entity) -> list[Action]:
    return [
        a
        for a in actor.actions
        if a.is_aoe and a.save_ability is not None and actor.cooldown_ready(a)
    ]


def _is_heal_action(action: Action) -> bool:
    if action.is_attack or action.is_aoe:
        return False
    if action.has_tag("dash") or action.has_tag("disengage") or action.has_tag("dodge"):
        return False
    if action.has_tag("second_wind") or action.has_tag("heal"):
        return True
    if action.damage_type is not DamageType.NONE:
        return False
    name = action.name.lower()
    return "леч" in name or "heal" in name or "дыхание" in name


def _heal_actions(actor: Entity) -> list[Action]:
    return [a for a in actor.actions if _is_heal_action(a) and actor.cooldown_ready(a)]


def _is_ranged_kit(actor: Entity) -> bool:
    attacks = _attack_actions(actor)
    if not attacks:
        return False
    return max(a.range_cells for a in attacks) > 1


def _preferred_attack(actor: Entity) -> Action | None:
    attacks = [a for a in _attack_actions(actor) if _action_ready(actor, a) or actor.resources.can_spend(a.action_type)]
    attacks = [a for a in _attack_actions(actor) if actor.cooldown_ready(a)]
    if not attacks:
        return None
    attacks.sort(
        key=lambda a: (
            a.range_cells,
            1 if a.action_type is ActionType.ACTION else 0,
        ),
        reverse=True,
    )
    return attacks[0]


def _adjacent_reaction_threats(engine: "CombatEngine", actor: Entity) -> list[Entity]:
    threats: list[Entity] = []
    for foe in pick_targets(engine, actor):
        if not foe.is_active_in_combat or not foe.can_act():
            continue
        if _dist(engine, actor, foe) != 1:
            continue
        if not foe.reaction_available:
            continue
        threats.append(foe)
    return threats


def _allies(engine: "CombatEngine", actor: Entity) -> list[Entity]:
    return [e for e in engine.entities if e.team == actor.team and e.is_alive]


def _needs_heal(ent: Entity) -> bool:
    if ent.has_condition(Condition.UNCONSCIOUS):
        return True
    if ent.max_hp <= 0:
        return False
    return (ent.hp or 0) < ent.max_hp * 0.5


def _pick_heal_target(engine: "CombatEngine", actor: Entity) -> Entity | None:
    allies = _allies(engine, actor)
    needy = [a for a in allies if _needs_heal(a)]
    if not needy:
        return None
    # Unconscious first, then lowest HP ratio
    needy.sort(
        key=lambda e: (
            0 if e.has_condition(Condition.UNCONSCIOUS) else 1,
            (e.hp or 0) / max(1, e.max_hp),
        )
    )
    return needy[0]


def _aoe_hits_ally(
    engine: "CombatEngine",
    actor: Entity,
    origin: Pos,
    radius: int,
) -> bool:
    for ally in _allies(engine, actor):
        if ally.id == actor.id:
            continue
        if not ally.is_alive:
            continue
        if engine.grid is not None:
            d = engine.grid.get_distance(origin, ally.position)
        else:
            d = chebyshev(origin, ally.position)
        if d <= radius:
            return True
    return False


def _count_enemies_in_aoe(
    engine: "CombatEngine",
    actor: Entity,
    origin: Pos,
    radius: int,
) -> int:
    n = 0
    for foe in pick_targets(engine, actor):
        if engine.grid is not None:
            d = engine.grid.get_distance(origin, foe.position)
        else:
            d = chebyshev(origin, foe.position)
        if d <= radius:
            n += 1
    return n


def _best_aoe_origin(
    engine: "CombatEngine",
    actor: Entity,
    action: Action,
) -> Pos | None:
    if engine.grid is None:
        return None
    best: Pos | None = None
    best_score = 0
    # Aim at enemy cells and nearby empty cells within spell range
    candidates: set[Pos] = set()
    for foe in pick_targets(engine, actor):
        fx, fy = foe.position
        for dx in range(-action.aoe_radius, action.aoe_radius + 1):
            for dy in range(-action.aoe_radius, action.aoe_radius + 1):
                cell = (fx + dx, fy + dy)
                if not engine.grid.is_in_bounds(cell):
                    continue
                if cell in engine.grid.obstacles:
                    continue
                if engine.grid.get_distance(actor.position, cell) > action.range_cells:
                    continue
                candidates.add(cell)
    for cell in candidates:
        if _aoe_hits_ally(engine, actor, cell, action.aoe_radius):
            continue
        score = _count_enemies_in_aoe(engine, actor, cell, action.aoe_radius)
        if score > best_score:
            best_score = score
            best = cell
    return best if best_score > 0 else None


def _safe_retreat_cell(engine: "CombatEngine", actor: Entity, *, min_range: int = 2) -> Pos | None:
    """Walkable cell away from reaction threats, preferably still able to shoot."""
    if engine.grid is None:
        return None
    threats = _adjacent_reaction_threats(engine, actor)
    budget = actor.resources.movement
    if budget <= 0:
        return None
    best: Pos | None = None
    best_key: tuple[int, int, int] | None = None
    ax, ay = actor.position
    for x in range(engine.grid.width):
        for y in range(engine.grid.height):
            pos = (x, y)
            if pos == actor.position:
                continue
            if not engine.grid.is_walkable(pos, ignore_id=actor.id):
                continue
            path = engine.grid.find_path(actor.position, pos, mover_id=actor.id)
            if not path:
                continue
            cost = engine.grid.path_cost(path)
            if cost <= 0 or cost > budget:
                continue
            # Must not end adjacent to a reaction threat
            if any(chebyshev(pos, t.position) <= 1 for t in threats):
                continue
            # Prefer cells that break adjacency to ALL active melee foes
            near_foes = sum(
                1
                for f in pick_targets(engine, actor)
                if f.is_active_in_combat and chebyshev(pos, f.position) <= 1
            )
            # Prefer staying in shooting distance of nearest target
            targets = pick_targets(engine, actor)
            shoot_pen = 0
            if targets:
                d = chebyshev(pos, targets[0].position)
                shoot_pen = 0 if d <= 6 else d
            key = (near_foes, shoot_pen, cost)
            if best_key is None or key < best_key:
                best_key = key
                best = pos
    return best


def _try_heal(engine: "CombatEngine", actor: Entity) -> bool:
    heals = [a for a in _heal_actions(actor) if _action_ready(actor, a)]
    if not heals:
        return False
    target = _pick_heal_target(engine, actor)
    if target is None:
        return False
    # Prefer self-heal for second_wind when self needs it
    for action in heals:
        if action.has_tag("second_wind") or action.range_cells == 0:
            if target.id != actor.id and _needs_heal(actor):
                target = actor
            if target.id != actor.id and action.range_cells == 0:
                continue
            try:
                return engine.execute_action(actor, action, target=actor if action.range_cells == 0 else target)
            except Exception:
                continue
        if engine.grid is not None and _dist(engine, actor, target) > action.range_cells:
            continue
        try:
            return engine.execute_action(actor, action, target=target)
        except Exception:
            continue
    return False


def _try_aoe(engine: "CombatEngine", actor: Entity) -> bool:
    for action in _aoe_actions(actor):
        if not _action_ready(actor, action):
            continue
        origin = _best_aoe_origin(engine, actor, action)
        if origin is None:
            continue
        try:
            return engine.execute_action(actor, action, target_pos=origin)
        except Exception:
            continue
    return False


def _try_attack(engine: "CombatEngine", actor: Entity, target: Entity) -> bool:
    action = _preferred_attack(actor)
    if action is None or not _action_ready(actor, action):
        # Try any ready attack in range
        for a in _attack_actions(actor):
            if not _action_ready(actor, a):
                continue
            if engine.grid is not None and _dist(engine, actor, target) > a.range_cells:
                continue
            try:
                return engine.execute_action(actor, a, target=target)
            except Exception:
                continue
        return False
    if engine.grid is not None and _dist(engine, actor, target) > action.range_cells:
        return False
    try:
        return engine.execute_action(actor, action, target=target)
    except Exception:
        return False


def _melee_engaged(engine: "CombatEngine", actor: Entity) -> Entity | None:
    for foe in pick_targets(engine, actor):
        if foe.is_active_in_combat and _dist(engine, actor, foe) <= 1:
            return foe
    return None


def _approach(engine: "CombatEngine", actor: Entity, target: Entity, *, desired_range: int) -> None:
    if engine.grid is None:
        return
    dist = _dist(engine, actor, target)
    if dist <= desired_range:
        return
    # Dash if still far after a normal approach would fail
    if actor.resources.movement < dist - desired_range:
        dash = _find_tagged(actor, "dash")
        if dash is not None:
            engine.execute_action(actor, dash)
    engine.approach_target(actor, target, desired_range=desired_range)


def take_turn(engine: "CombatEngine", actor: Entity | None = None) -> bool:
    """
    Execute one full tactical AI turn for ``actor``.

    Returns True if at least one meaningful action/move was performed.
    Emits combat events so UI VFX can animate the sequence while ``is_busy``.
    """
    actor = actor or engine.current_actor
    if actor is None or not actor.can_act() or engine.is_finished:
        return False

    did_something = False

    # 1) Support / heal allies (or self)
    if _try_heal(engine, actor):
        did_something = True
        if engine.is_finished or not actor.can_act():
            return True

    targets = pick_targets(engine, actor)
    if not targets:
        dodge = _find_tagged(actor, "dodge")
        if dodge is not None:
            engine.execute_action(actor, dodge)
            return True
        return did_something

    ranged = _is_ranged_kit(actor)
    threats = _adjacent_reaction_threats(engine, actor)

    # 2) Ranged / casters: break melee threateners before shooting
    if ranged and threats:
        dis = _find_tagged(actor, "disengage")
        retreated = False
        if dis is not None:
            engine.execute_action(actor, dis)
            did_something = True
            dest = _safe_retreat_cell(engine, actor)
            if dest is not None:
                try:
                    engine.move_entity(actor, dest)
                    retreated = True
                    did_something = True
                except Exception:
                    retreated = False
        if not retreated and _adjacent_reaction_threats(engine, actor):
            dodge = _find_tagged(actor, "dodge")
            if dodge is not None:
                engine.execute_action(actor, dodge)
                return True

    # 3) AOE if safe and valuable
    if _try_aoe(engine, actor):
        return True

    # 4) Melee: stay glued to an active foe (no pointless OA walks)
    engaged = _melee_engaged(engine, actor)
    if engaged is not None and not ranged:
        if _try_attack(engine, actor, engaged):
            return True
        # Can't attack (no action left?) — hold position
        return did_something

    # 5) Close / shoot primary target
    target = targets[0]
    action = _preferred_attack(actor)
    desired = action.range_cells if action is not None else 1

    if engaged is None or ranged:
        # Don't leave a threatened melee square without disengage (melee kits)
        if not ranged and threats and not actor.is_disengaged:
            if _try_attack(engine, actor, threats[0]):
                return True
            dodge = _find_tagged(actor, "dodge")
            if dodge is not None:
                engine.execute_action(actor, dodge)
                return True
            return did_something

        before = actor.position
        _approach(engine, actor, target, desired_range=desired)
        if actor.position != before:
            did_something = True

    targets = pick_targets(engine, actor)
    if targets and _try_attack(engine, actor, targets[0]):
        return True

    # Bonus attack if still available (e.g. shield bash)
    if actor.resources.bonus_action and not engine.is_finished:
        for a in actor.actions:
            if (
                a.action_type is ActionType.BONUS_ACTION
                and a.is_attack
                and actor.cooldown_ready(a)
            ):
                foes = pick_targets(engine, actor)
                if not foes:
                    break
                if engine.grid is not None and _dist(engine, actor, foes[0]) > a.range_cells:
                    break
                try:
                    if engine.execute_action(actor, a, foes[0]):
                        return True
                except Exception:
                    pass
                break

    if not did_something:
        dodge = _find_tagged(actor, "dodge")
        if dodge is not None and threats:
            engine.execute_action(actor, dodge)
            return True
    return did_something
