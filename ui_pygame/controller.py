"""Input / turn loop for pygame tactical combat + app states."""

from __future__ import annotations

from collections import deque
from typing import Any, Callable, Sequence

import pygame

from combat_engine.engine import CombatEngine, MovementError, OutOfRangeError
from combat_engine.grid import BattleGrid, Pos, chebyshev
from combat_engine.hit_chance import HitEstimate, estimate_hit_chance
from combat_engine.loader import (
    ENEMY_TEAM,
    ContentLibrary,
    PLAYER_TEAM,
    build_encounter,
)
from combat_engine.models import Action, DamageType, Entity
from ui_pygame.audio import CombatAudio, get_audio
from ui_pygame.inspector import UnitInspector
from ui_pygame.renderer import CombatRenderer, WINDOW_H, WINDOW_W
from ui_pygame.setup import SetupScreen
from ui_pygame.vfx import VFXManager


AI_DELAY_MS = 650
AI_END_DELAY_MS = 500


def reachable_cells(grid: BattleGrid, actor: Entity) -> set[Pos]:
    """Cells the actor can end a move on with remaining movement (BFS)."""
    budget = actor.resources.movement
    if budget <= 0 or grid is None:
        return set()
    start = actor.position
    found: set[Pos] = set()
    queue: deque[tuple[Pos, int]] = deque([(start, 0)])
    best: dict[Pos, int] = {start: 0}
    while queue:
        pos, dist = queue.popleft()
        if dist > 0:
            found.add(pos)
        if dist >= budget:
            continue
        x, y = pos
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nxt = (x + dx, y + dy)
                nd = dist + 1
                if nd > budget:
                    continue
                if not grid.is_walkable(nxt, ignore_id=actor.id):
                    continue
                prev = best.get(nxt)
                if prev is not None and prev <= nd:
                    continue
                best[nxt] = nd
                queue.append((nxt, nd))
    return found


def _is_tactical_action(action: Action | None) -> bool:
    return action is not None and (
        action.has_tag("dash") or action.has_tag("disengage") or action.has_tag("dodge")
    )


def _is_heal_action(action: Action | None) -> bool:
    return (
        action is not None
        and not action.is_attack
        and action.damage_type is DamageType.NONE
        and not _is_tactical_action(action)
    )


def _is_aoe_action(action: Action | None) -> bool:
    return action is not None and action.aoe_radius > 0 and action.save_ability is not None


class CombatController:
    def __init__(
        self,
        *,
        rng_seed: int = 42,
        encounter: dict[str, Any] | None = None,
        library: ContentLibrary | None = None,
        embedded: bool = False,
        engine: CombatEngine | None = None,
        grid: BattleGrid | None = None,
        entities: list[Entity] | None = None,
    ) -> None:
        self.rng_seed = rng_seed
        self.library = library or ContentLibrary()
        self.embedded = embedded
        self.encounter = encounter or {
            "map_id": "ruins",
            "hero_ids": ["fighter", "archer"],
            "monster_ids": ["goblin", "goblin"],
        }
        self.renderer = CombatRenderer()
        self.vfx = VFXManager()
        self.audio: CombatAudio = get_audio()
        self.inspector = UnitInspector()
        self.engine: CombatEngine
        self.grid: BattleGrid
        self.entities: list[Entity]
        self.log_lines: list[str] = []
        self.selected_action_index = 0
        self.hover: Pos | None = None
        self.hover_entity_id: str | None = None
        self.mouse_pos: tuple[int, int] = (0, 0)
        self.end_turn_rect = pygame.Rect(0, 0, 0, 0)
        self.flee_rect = pygame.Rect(0, 0, 0, 0)
        self.new_party_rect = pygame.Rect(0, 0, 0, 0)
        self.action_rects: list[pygame.Rect] = []
        self._ai_busy = False
        self._ai_phase: str | None = None
        self._ai_due_ms = 0
        self._skip_busy = False
        self._skip_due_ms = 0
        self._flee_armed = False
        self.request_menu = False
        self.request_return = False
        self.fled = False
        self.hover_action_index: int | None = None
        self.briefing_title = ""
        self.briefing_lines: list[str] = []
        self.briefing_open = False
        if engine is not None and grid is not None and entities is not None:
            self._bind_engine(engine, grid, entities, start=True)
        else:
            self._rebuild()

    def _bind_engine(
        self,
        engine: CombatEngine,
        grid: BattleGrid,
        entities: list[Entity],
        *,
        start: bool,
    ) -> None:
        self.engine = engine
        self.grid = grid
        self.entities = list(entities)
        self.log_lines = []
        self.selected_action_index = 0
        self.hover = None
        self.hover_entity_id = None
        self.mouse_pos = (0, 0)
        self._ai_busy = False
        self._ai_phase = None
        self._ai_due_ms = 0
        self._skip_busy = False
        self._skip_due_ms = 0
        self.request_menu = False
        self.request_return = False
        self.fled = False
        self._flee_armed = False
        self.hover_action_index = None
        self.vfx.clear()
        self.vfx.sync_entities(self.entities)
        self.inspector.clear()
        self.engine.event_bus.subscribe(self._on_event)
        if start and not self.engine._started:  # noqa: SLF001 — lifecycle gate
            self.engine.start()
        self._maybe_schedule_ai()

    def set_briefing(self, title: str, lines: Sequence[str]) -> None:
        self.briefing_title = title
        self.briefing_lines = [str(x) for x in lines if str(x).strip()]
        self.briefing_open = bool(self.briefing_lines)

    def dismiss_briefing(self) -> None:
        self.briefing_open = False

    def _rebuild(self) -> None:
        if self.embedded and hasattr(self, "engine"):
            # Story fights: rebuild by replaying same encounter dict if present
            pass
        engine, grid = build_encounter(
            self.encounter["map_id"],
            list(self.encounter["hero_ids"]),
            list(self.encounter["monster_ids"]),
            rng_seed=self.rng_seed,
            data_dir=self.library.data_dir,
        )
        self._bind_engine(engine, grid, list(engine.entities), start=True)

    def _on_event(self, event) -> None:
        self.log_lines.append(event.message)
        self.vfx.handle_event(event, entities=self.entities)
        payload = dict(event.payload or {})
        if event.type == "AttackRolled":
            # Prefer ranged SFX when the attacker's matching action is ranged
            attacker = next(
                (e for e in self.entities if e.id == payload.get("attacker_id")),
                None,
            )
            action_name = str(payload.get("action_name", ""))
            ranged = False
            if attacker is not None:
                for action in attacker.actions:
                    if action.name == action_name and action.range_cells > 1:
                        ranged = True
                        break
            if payload.get("is_crit") and payload.get("hit"):
                self.audio.play("crit_hit")
            elif not payload.get("hit"):
                self.audio.play("miss")
            elif ranged:
                self.audio.play("ranged_shot")
            else:
                self.audio.play("melee_hit")
        else:
            self.audio.handle_combat_event(event.type, payload)

    def restart(self) -> None:
        self._rebuild()

    def _is_player_turn(self) -> bool:
        actor = self.engine.current_actor
        return (
            not self.engine.is_finished
            and actor is not None
            and actor.team == PLAYER_TEAM
            and not self._ai_busy
            and not self.vfx.is_busy
            and not self.briefing_open
        )

    def help_action(self) -> Action | None:
        actor = self.engine.current_actor
        if actor is None or not actor.actions:
            return None
        idx = self.selected_action_index
        if self.hover_action_index is not None and 0 <= self.hover_action_index < len(actor.actions):
            idx = self.hover_action_index
        idx = max(0, min(idx, len(actor.actions) - 1))
        return actor.actions[idx]

    def selected_action(self) -> Action | None:
        actor = self.engine.current_actor
        if actor is None or not actor.actions:
            return None
        idx = max(0, min(self.selected_action_index, len(actor.actions) - 1))
        return actor.actions[idx]

    def compute_reachable(self) -> set[Pos]:
        if not self._is_player_turn():
            return set()
        actor = self.engine.current_actor
        assert actor is not None
        return reachable_cells(self.grid, actor)

    def path_preview(self, reachable: set[Pos]) -> list[Pos]:
        if not self._is_player_turn() or self.hover is None:
            return []
        actor = self.engine.current_actor
        assert actor is not None
        if self.hover not in reachable:
            return []
        return self.grid.find_path(actor.position, self.hover, mover_id=actor.id)

    def aim_target(self) -> Entity | None:
        if not self._is_player_turn() or self.hover is None:
            return None
        actor = self.engine.current_actor
        action = self.selected_action()
        if actor is None or action is None:
            return None
        if not actor.resources.can_spend(action.action_type):
            return None
        if not actor.cooldown_ready(action):
            return None
        if _is_aoe_action(action):
            return None
        eid = self.grid.entity_at(self.hover)
        if eid is None:
            return None
        target = next((e for e in self.entities if e.id == eid and e.is_alive), None)
        if target is None:
            return None
        if chebyshev(actor.position, target.position) > action.range_cells:
            return None
        if _is_heal_action(action):
            if action.has_tag("second_wind") or action.range_cells == 0:
                return actor if target.id == actor.id else None
            return target if target.team == actor.team else None
        if action.is_attack and target.team != actor.team:
            return target
        return None

    def aim_enemy(self) -> Entity | None:
        t = self.aim_target()
        actor = self.engine.current_actor
        if t is None or actor is None or t.team == actor.team:
            return None
        return t

    def aoe_preview_cells(self) -> set[Pos]:
        """Cells highlighted for the selected AOE spell under the cursor."""
        if not self._is_player_turn() or self.hover is None:
            return set()
        actor = self.engine.current_actor
        action = self.selected_action()
        if actor is None or action is None or not _is_aoe_action(action):
            return set()
        if not actor.resources.can_spend(action.action_type):
            return set()
        if not actor.cooldown_ready(action):
            return set()
        if chebyshev(actor.position, self.hover) > action.range_cells:
            return set()
        if self.hover in self.grid.obstacles:
            return set()
        cells: set[Pos] = set()
        ox, oy = self.hover
        r = action.aoe_radius
        for x in range(ox - r, ox + r + 1):
            for y in range(oy - r, oy + r + 1):
                if max(abs(x - ox), abs(y - oy)) <= r:
                    if self.grid.is_in_bounds((x, y)) and (x, y) not in self.grid.obstacles:
                        cells.add((x, y))
        return cells

    def _maybe_schedule_ai(self) -> None:
        if self.engine.is_finished:
            return
        actor = self.engine.current_actor
        if actor is None:
            self._ai_busy = False
            self._ai_phase = None
            return
        if actor.team == PLAYER_TEAM:
            self._ai_busy = False
            self._ai_phase = None
            # Auto-skip unconscious / stunned player turns after death-save VFX
            if actor.is_alive and not actor.can_act():
                self._skip_busy = True
                self._skip_due_ms = pygame.time.get_ticks() + AI_END_DELAY_MS
            return
        self._ai_busy = True
        self._ai_phase = "act"
        self._ai_due_ms = pygame.time.get_ticks() + AI_DELAY_MS
        self.inspector.clear()

    def _ai_act(self) -> None:
        if self.engine.is_finished:
            self._ai_busy = False
            self._ai_phase = None
            return
        actor = self.engine.current_actor
        if actor is None or actor.team == PLAYER_TEAM:
            self._ai_busy = False
            self._ai_phase = None
            return
        self.inspector.clear()
        if actor.can_act():
            # combat_engine.ai.take_turn via auto_act (VFX plays queued events)
            self.engine.auto_act(actor)
        self._ai_phase = "end"
        self._ai_due_ms = pygame.time.get_ticks() + AI_END_DELAY_MS

    def _ai_end_turn(self) -> None:
        if not self.engine.is_finished:
            self.engine.advance()
        self._ai_busy = False
        self._ai_phase = None
        self._maybe_schedule_ai()

    def update(self, dt: float = 1 / 60) -> None:
        self.vfx.update(dt)
        if self.briefing_open:
            return
        if self._skip_busy:
            if self.vfx.is_busy:
                return
            if pygame.time.get_ticks() < self._skip_due_ms:
                return
            self._skip_busy = False
            if not self.engine.is_finished:
                self.engine.advance()
                self._maybe_schedule_ai()
            return
        if not self._ai_busy or self._ai_phase is None:
            return
        # Hold AI until movement / attack VFX finish so turns read sequentially
        if self.vfx.is_busy:
            return
        if pygame.time.get_ticks() < self._ai_due_ms:
            return
        if self._ai_phase == "act":
            self._ai_act()
        elif self._ai_phase == "end":
            self._ai_end_turn()

    def end_player_turn(self) -> None:
        if not self._is_player_turn():
            return
        self.engine.advance()
        self._maybe_schedule_ai()

    def select_action(self, index: int) -> None:
        actor = self.engine.current_actor
        if actor is None or index < 0 or index >= len(actor.actions):
            return
        self.selected_action_index = index

    def _ready_attack_action(self, actor: Entity, preferred: Action | None) -> Action | None:
        """Attack to use on LMB vs foe: selected weapon if valid, else first ready attack."""
        candidates: list[Action] = []
        if (
            preferred is not None
            and preferred.is_attack
            and not _is_tactical_action(preferred)
            and not _is_aoe_action(preferred)
        ):
            candidates.append(preferred)
        for action in actor.actions:
            if action in candidates:
                continue
            if (
                action.is_attack
                and not _is_tactical_action(action)
                and not _is_aoe_action(action)
            ):
                candidates.append(action)
        for action in candidates:
            if actor.resources.can_spend(action.action_type) and actor.cooldown_ready(action):
                return action
        return None

    def try_click_cell(self, pos: Pos) -> None:
        if not self._is_player_turn():
            return
        actor = self.engine.current_actor
        assert actor is not None
        action = self.selected_action()

        # Empty-cell / hotkey: tactical stays on the selected chip.
        # Enemy click always prefers a real attack (Dash selected must not eat the click).
        eid = self.grid.entity_at(pos)
        if eid is not None:
            target = next((e for e in self.entities if e.id == eid and e.is_alive), None)
            if target is not None:
                hostile = target.team != actor.team
                if (
                    action is not None
                    and _is_heal_action(action)
                    and (action.has_tag("second_wind") or action.range_cells == 0)
                    and target.id == actor.id
                ):
                    try:
                        self.engine.execute_action(actor, action, target=actor)
                    except OutOfRangeError:
                        self.log_lines.append("Лечение недоступно.")
                    return
                if hostile:
                    attack = self._ready_attack_action(actor, action)
                    if attack is None:
                        self.log_lines.append("Нет доступной атаки (действие уже потрачено?).")
                        return
                    dist = chebyshev(actor.position, target.position)
                    if dist > attack.range_cells:
                        before = actor.position
                        self.engine.approach_target(
                            actor, target, desired_range=attack.range_cells
                        )
                        if actor.position != before:
                            self.log_lines.append(
                                f"{actor.name} сближается с {target.name}…"
                            )
                        dist = chebyshev(actor.position, target.position)
                        if dist > attack.range_cells:
                            self.log_lines.append(
                                f"Далеко для «{attack.name}» "
                                f"(нужно ≤{attack.range_cells} кл, сейчас {dist})."
                            )
                            return
                    try:
                        self.engine.execute_action(actor, attack, target)
                    except OutOfRangeError:
                        self.log_lines.append(f"«{attack.name}» вне досягаемости.")
                    return
                if action is not None and _is_heal_action(action) and not hostile:
                    try:
                        self.engine.execute_action(actor, action, target)
                    except OutOfRangeError:
                        self.log_lines.append("Цель вне досягаемости лечения.")
                    return

        if action is not None and _is_tactical_action(action):
            self._try_tactical(action)
            return

        if action is not None and _is_aoe_action(action):
            try:
                self.engine.execute_action(actor, action, target_pos=pos)
            except OutOfRangeError:
                self.log_lines.append("Слишком далеко для зоны.")
            return

        reachable = reachable_cells(self.grid, actor)
        if pos in reachable:
            try:
                self.engine.move_entity(actor, pos)
            except MovementError as err:
                self.log_lines.append(str(err) or "Нельзя туда пройти.")

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Return False to quit the app."""
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN:
            return self._on_key(event.key)
        if event.type == pygame.MOUSEMOTION:
            self.mouse_pos = event.pos
            self.hover_action_index = None
            for i, rect in enumerate(self.action_rects):
                if rect.collidepoint(*event.pos):
                    self.hover_action_index = i
                    break
            bar_hit = self.renderer.initiative_bar.hit_test(*event.pos)
            self.hover_entity_id = bar_hit
            if bar_hit is None:
                self.hover = self.renderer.pos_at_pixel(*event.pos, self.grid)
            else:
                # Keep grid hover on the hovered fighter for aim/path clarity
                ent = next((e for e in self.entities if e.id == bar_hit), None)
                self.hover = ent.position if ent is not None and ent.is_alive else None
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.briefing_open:
                self.dismiss_briefing()
                return True
            self._on_click(event.pos)
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            if self.briefing_open:
                return True
            self._on_right_click(event.pos)
            return True
        return True

    def _on_key(self, key: int) -> bool:
        if self.briefing_open:
            if key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_ESCAPE):
                self.dismiss_briefing()
            return True
        if key == pygame.K_ESCAPE:
            if self.inspector.open:
                self.inspector.clear()
                return True
            if self.embedded:
                if self.engine.is_finished:
                    self.vfx.clear()
                    self.request_return = True
                else:
                    self._try_flee()
                return True
            return False
        if key == pygame.K_v:
            enabled = self.audio.toggle_mute()
            self.log_lines.append("Звук: вкл." if enabled else "Звук: выкл.")
            return True
        if key == pygame.K_m and self.engine.is_finished:
            self.vfx.clear()
            if self.embedded:
                self.request_return = True
            else:
                self.request_menu = True
            return True
        if key == pygame.K_RETURN and self.embedded and self.engine.is_finished:
            self.vfx.clear()
            self.request_return = True
            return True
        if key == pygame.K_r:
            if self.embedded:
                # Story mode: R also returns after fight (restart would need host rebuild)
                if self.engine.is_finished:
                    self.vfx.clear()
                    self.request_return = True
                return True
            self.restart()
            return True
        if self.engine.is_finished:
            return True
        if key == pygame.K_SPACE:
            self.end_player_turn()
            return True
        if key == pygame.K_q:
            self._try_tactical_tag("dash")
            return True
        if key == pygame.K_e:
            self._try_tactical_tag("disengage")
            return True
        if key == pygame.K_x:
            self._try_tactical_tag("dodge")
            return True
        if pygame.K_1 <= key <= pygame.K_9:
            self.select_action(key - pygame.K_1)
            return True
        return True

    def _try_flee(self, *, confirm: bool = False) -> None:
        """Leave an embedded story fight as a loss (no clear_flag). Esc asks once."""
        if not self.embedded or self.engine.is_finished:
            return
        if not confirm and not self._flee_armed:
            self._flee_armed = True
            self.log_lines.append("Ещё раз Esc (или «Бежать») — отступить из боя.")
            return
        self.fled = True
        self._flee_armed = False
        self.log_lines.append("Вы отступаете из боя!")
        self.engine._finish(ENEMY_TEAM)  # noqa: SLF001 — intentional abort
        self.vfx.clear()
        self.request_return = True

    def _try_tactical_tag(self, tag: str) -> None:
        if not self._is_player_turn():
            return
        actor = self.engine.current_actor
        if actor is None:
            return
        action = next((a for a in actor.actions if a.has_tag(tag)), None)
        if action is None:
            return
        self._try_tactical(action)

    def _try_tactical(self, action: Action) -> None:
        if not self._is_player_turn():
            return
        actor = self.engine.current_actor
        if actor is None or not _is_tactical_action(action):
            return
        if not actor.resources.can_spend(action.action_type) or not actor.cooldown_ready(action):
            return
        self.engine.execute_action(actor, action)

    def _on_click(self, mouse_pos: tuple[int, int]) -> None:
        mx, my = mouse_pos
        if self.engine.is_finished:
            if self.new_party_rect.collidepoint(mx, my):
                self.vfx.clear()
                if self.embedded:
                    self.request_return = True
                else:
                    self.request_menu = True
            return
        if self.end_turn_rect.collidepoint(mx, my):
            self.end_player_turn()
            return
        if self.flee_rect.width > 0 and self.flee_rect.collidepoint(mx, my):
            self._try_flee(confirm=True)
            return
        for i, rect in enumerate(self.action_rects):
            if rect.collidepoint(mx, my):
                actor = self.engine.current_actor
                if (
                    actor is not None
                    and 0 <= i < len(actor.actions)
                    and _is_tactical_action(actor.actions[i])
                ):
                    self._try_tactical(actor.actions[i])
                else:
                    self.select_action(i)
                return
        cell = self.renderer.pos_at_pixel(mx, my, self.grid)
        if cell is None:
            self.inspector.clear()
            return
        # Empty cell LMB closes inspector
        eid = self.grid.entity_at(cell)
        if eid is None:
            self.inspector.clear()
        self.try_click_cell(cell)

    def _on_right_click(self, mouse_pos: tuple[int, int]) -> None:
        cell = self.renderer.pos_at_pixel(*mouse_pos, self.grid)
        if cell is None:
            self.inspector.clear()
            return
        eid = self.grid.entity_at(cell)
        if eid is None:
            self.inspector.clear()
            return
        ent = next((e for e in self.entities if e.id == eid and e.is_alive), None)
        self.inspector.toggle(ent)

    def _hit_estimate(self) -> HitEstimate | None:
        if not self._is_player_turn():
            return None
        actor = self.engine.current_actor
        action = self.selected_action()
        if actor is None or action is None:
            return None
        if _is_tactical_action(action):
            return estimate_hit_chance(actor, action, None, grid=self.grid)
        if _is_aoe_action(action):
            # Preview vs hovered enemy if any, else DC-only
            aim = self.aim_enemy()
            return estimate_hit_chance(actor, action, aim, grid=self.grid)
        if _is_heal_action(action):
            return estimate_hit_chance(actor, action, actor, grid=self.grid)
        target = self.aim_target()
        if target is None:
            return None
        return estimate_hit_chance(actor, action, target, grid=self.grid)

    def draw(self, surface: pygame.Surface) -> None:
        actor = self.engine.current_actor
        if actor is not None and actor.actions:
            self.selected_action_index = max(
                0, min(self.selected_action_index, len(actor.actions) - 1)
            )
        reachable = self.compute_reachable()
        self.renderer.draw(
            surface,
            engine=self.engine,
            grid=self.grid,
            entities=self.entities,
            log_lines=self.log_lines,
            selected_action_index=self.selected_action_index,
            hover=self.hover,
            reachable=reachable,
            path_preview=self.path_preview(reachable),
            aim_enemy=self.aim_enemy(),
            end_turn_rect=self.end_turn_rect,
            action_rects=self.action_rects,
            new_party_rect=self.new_party_rect,
            flee_rect=self.flee_rect,
            vfx=self.vfx,
            aoe_preview=self.aoe_preview_cells(),
            hover_entity_id=self.hover_entity_id,
            mouse_pos=self.mouse_pos if self.hover_entity_id else None,
            hit_estimate=self._hit_estimate(),
            cursor_pos=self.mouse_pos,
            audio_muted=not self.audio.enabled,
            show_flee=self.embedded,
            help_action=self.help_action(),
            briefing_title=self.briefing_title if self.briefing_open else "",
            briefing_lines=self.briefing_lines if self.briefing_open else None,
        )
        if not self.briefing_open:
            self.inspector.draw(surface)


def run_game(*, rng_seed: int = 42, tick: Callable[[], None] | None = None) -> None:
    """Main pygame loop: SETUP → BATTLE."""
    pygame.init()
    pygame.display.set_caption("Тактический бой — конструктор")
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
    clock = pygame.time.Clock()
    library = ContentLibrary()
    setup = SetupScreen(library)
    battle: CombatController | None = None
    state = "SETUP"
    running = True

    while running:
        dt = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if state == "SETUP":
                result = setup.handle_event(event)
                if result == "quit":
                    running = False
                elif result == "start":
                    battle = CombatController(
                        rng_seed=rng_seed,
                        encounter=setup.build_kwargs(),
                        library=library,
                    )
                    state = "BATTLE"
            else:
                assert battle is not None
                if not battle.handle_event(event):
                    running = False
                elif battle.request_menu:
                    battle.vfx.clear()
                    battle = None
                    state = "SETUP"

        if not running:
            break

        if state == "BATTLE" and battle is not None:
            battle.update(dt)
            if battle.request_menu:
                battle.vfx.clear()
                battle = None
                state = "SETUP"
                continue
            battle.draw(screen)
        else:
            setup.draw(screen)

        if tick:
            tick()
        pygame.display.flip()

    pygame.quit()
