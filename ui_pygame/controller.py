"""Input / turn loop for pygame tactical combat + app states."""

from __future__ import annotations

from collections import deque
from typing import Any, Callable

import pygame

from combat_engine.engine import CombatEngine, MovementError, OutOfRangeError
from combat_engine.grid import BattleGrid, Pos, chebyshev
from combat_engine.loader import ContentLibrary, PLAYER_TEAM, build_encounter
from combat_engine.models import Action, DamageType, Entity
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


def _is_heal_action(action: Action | None) -> bool:
    return (
        action is not None
        and not action.is_attack
        and action.damage_type is DamageType.NONE
    )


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
        self.engine: CombatEngine
        self.grid: BattleGrid
        self.entities: list[Entity]
        self.log_lines: list[str] = []
        self.selected_action_index = 0
        self.hover: Pos | None = None
        self.end_turn_rect = pygame.Rect(0, 0, 0, 0)
        self.new_party_rect = pygame.Rect(0, 0, 0, 0)
        self.action_rects: list[pygame.Rect] = []
        self._ai_busy = False
        self._ai_phase: str | None = None
        self._ai_due_ms = 0
        self.request_menu = False
        self.request_return = False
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
        self._ai_busy = False
        self._ai_phase = None
        self._ai_due_ms = 0
        self.request_menu = False
        self.request_return = False
        self.vfx.clear()
        self.vfx.sync_entities(self.entities)
        self.engine.event_bus.subscribe(self._on_event)
        if start and not self.engine._started:  # noqa: SLF001 — lifecycle gate
            self.engine.start()
        self._maybe_schedule_ai()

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
        )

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
        eid = self.grid.entity_at(self.hover)
        if eid is None:
            return None
        target = next((e for e in self.entities if e.id == eid and e.is_alive), None)
        if target is None:
            return None
        if chebyshev(actor.position, target.position) > action.range_cells:
            return None
        if not actor.resources.can_spend(action.action_type):
            return None
        if not actor.cooldown_ready(action):
            return None
        if _is_heal_action(action):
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

    def _maybe_schedule_ai(self) -> None:
        if self.engine.is_finished:
            return
        actor = self.engine.current_actor
        if actor is None or actor.team == PLAYER_TEAM:
            self._ai_busy = False
            self._ai_phase = None
            return
        self._ai_busy = True
        self._ai_phase = "act"
        self._ai_due_ms = pygame.time.get_ticks() + AI_DELAY_MS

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
        if actor.can_act():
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

    def try_click_cell(self, pos: Pos) -> None:
        if not self._is_player_turn():
            return
        actor = self.engine.current_actor
        assert actor is not None
        action = self.selected_action()

        eid = self.grid.entity_at(pos)
        if eid is not None:
            target = next((e for e in self.entities if e.id == eid and e.is_alive), None)
            if target is not None and action is not None:
                hostile = target.team != actor.team
                if action.is_attack and hostile:
                    try:
                        self.engine.execute_action(actor, action, target)
                    except OutOfRangeError:
                        pass
                    return
                if _is_heal_action(action) and not hostile:
                    try:
                        self.engine.execute_action(actor, action, target)
                    except OutOfRangeError:
                        pass
                    return

        reachable = reachable_cells(self.grid, actor)
        if pos in reachable:
            try:
                self.engine.move_entity(actor, pos)
            except MovementError:
                pass

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Return False to quit the app."""
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN:
            return self._on_key(event.key)
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.renderer.pos_at_pixel(*event.pos, self.grid)
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._on_click(event.pos)
            return True
        return True

    def _on_key(self, key: int) -> bool:
        if key == pygame.K_ESCAPE:
            if self.embedded:
                if self.engine.is_finished:
                    self.vfx.clear()
                    self.request_return = True
                return True
            return False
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
        if pygame.K_1 <= key <= pygame.K_9:
            self.select_action(key - pygame.K_1)
            return True
        return True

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
        for i, rect in enumerate(self.action_rects):
            if rect.collidepoint(mx, my):
                self.select_action(i)
                return
        cell = self.renderer.pos_at_pixel(mx, my, self.grid)
        if cell is not None:
            self.try_click_cell(cell)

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
            vfx=self.vfx,
        )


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
