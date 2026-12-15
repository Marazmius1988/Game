"""Modal tactical combat over world/interior using combat_engine + ui_pygame."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game.characters.stats import CharacterSheet
from game.gameplay.encounters import (
    EncounterSpec,
    build_story_combat,
    sync_sheet_after_combat,
)
from game.gameplay.party import PartyState
from game.scenes.base import Scene
from ui_pygame.controller import CombatController


class CombatScene(Scene):
    def __init__(self, host: Scene, spec: EncounterSpec, *, rng_seed: int = 42) -> None:
        self.host = host
        self.spec = spec
        self.party: PartyState = getattr(host, "party", None) or host.world.party  # type: ignore[attr-defined]
        sheet: CharacterSheet = self._sheet()
        engine, grid, entities = build_story_combat(spec, sheet, rng_seed=rng_seed)
        self.ctrl = CombatController(
            rng_seed=rng_seed,
            embedded=True,
            engine=engine,
            grid=grid,
            entities=entities,
        )
        self._resolved = False
        if spec.intro:
            self.ctrl.log_lines.insert(0, spec.intro)

    def _sheet(self) -> CharacterSheet:
        world = self._world()
        return world.player.sheet

    def _world(self):
        return self.host if hasattr(self.host, "player") and hasattr(self.host, "party") else self.host.world  # type: ignore[attr-defined]

    def _finish(self) -> Scene:
        if self._resolved:
            return self.host
        self._resolved = True
        engine = self.ctrl.engine
        won = engine.winning_team == "Герои"
        hero = next((e for e in engine.entities if e.team == "Герои"), None)
        sheet = self._sheet()
        if hero is not None:
            sync_sheet_after_combat(sheet, hero, won=won)
        world = self._world()
        world._sheet_line = world._font.render(  # noqa: SLF001
            sheet.summary_line(), True, (210, 200, 170)
        )
        if won:
            self.party.set_flag(self.spec.clear_flag)
            world._status_msg = f"Победа: {self.spec.title}"
        else:
            world._status_msg = f"Поражение… Вы отступаете (HP {sheet.hp})."
        world._status_timer = 3.5
        # Interior host may show cleared examine text via flags
        if hasattr(self.host, "_msg"):
            if won:
                self.host._msg = f"Враг повержен: {self.spec.title}."  # noqa: SLF001
            else:
                self.host._msg = "Вы едва унесли ноги."  # noqa: SLF001
            self.host._msg_timer = 3.5  # noqa: SLF001
        self.ctrl.vfx.clear()
        return self.host

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if not self.ctrl.handle_event(event):
                # Embedded Esc during fight is ignored; False only if non-embedded
                continue
            if self.ctrl.request_return:
                return self._finish()
        return None

    def update(self, dt: float) -> Optional[Scene]:
        self.ctrl.update(dt)
        if self.ctrl.request_return:
            return self._finish()
        return None

    def draw(self, surface: pygame.Surface) -> None:
        self.ctrl.draw(surface)
