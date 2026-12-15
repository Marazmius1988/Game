"""Modal tactical combat over world/interior using combat_engine + ui_pygame."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game.characters.stats import CharacterSheet
from game.gameplay.combat_bridge import (
    BattleSyncResult,
    apply_battle_result,
    build_campaign_combat,
    party_combat_sheets,
)
from game.gameplay.encounters import EncounterSpec
from game.gameplay.party import PartyState
from game.gfx.fonts import get_font
from game.scenes.base import Scene
from ui_pygame.controller import CombatController


class CombatScene(Scene):
    def __init__(self, host: Scene, spec: EncounterSpec, *, rng_seed: int = 42) -> None:
        self.host = host
        self.spec = spec
        self.rng_seed = rng_seed
        self.party: PartyState = getattr(host, "party", None) or host.world.party  # type: ignore[attr-defined]
        sheet: CharacterSheet = self._sheet()
        # Ensure starting weapon is in inventory for bridge mapping
        if sheet.equipped_weapon_id and not self.party.inventory.has(sheet.equipped_weapon_id):
            self.party.inventory.add(sheet.equipped_weapon_id, 1)

        engine, grid, entities, monster_ids = build_campaign_combat(
            spec, self.party, sheet, rng_seed=rng_seed
        )
        self._monster_ids = list(monster_ids)
        self._sheets = party_combat_sheets(self.party, sheet)
        self.ctrl = CombatController(
            rng_seed=rng_seed,
            embedded=True,
            engine=engine,
            grid=grid,
            entities=entities,
        )
        self._resolved = False
        self._sync: BattleSyncResult | None = None
        self._reward_font = get_font("consolas", 16)
        if spec.intro:
            self.ctrl.log_lines.insert(0, spec.intro)
        from combat_engine.loader import PLAYER_TEAM

        briefing = list(spec.briefing or ())
        if not briefing and spec.intro:
            briefing = [spec.intro]
        foes = [e.name for e in entities if e.team != PLAYER_TEAM]
        unique_foes: list[str] = []
        for name in foes:
            if name not in unique_foes:
                unique_foes.append(name)
        if unique_foes:
            briefing.append("Противники: " + ", ".join(unique_foes) + ".")
        if briefing:
            self.ctrl.set_briefing(spec.title or "Бой", briefing)

    def _sheet(self) -> CharacterSheet:
        world = self._world()
        return world.player.sheet

    def _world(self):
        return self.host if hasattr(self.host, "player") and hasattr(self.host, "party") else self.host.world  # type: ignore[attr-defined]

    def _ensure_sync(self) -> BattleSyncResult:
        if self._sync is not None:
            return self._sync
        self._sync = apply_battle_result(
            party=self.party,
            sheets=self._sheets,
            engine=self.ctrl.engine,
            monster_ids=self._monster_ids,
            rng_seed=self.rng_seed,
        )
        return self._sync

    def _finish(self) -> Scene:
        if self._resolved:
            return self.host
        self._resolved = True
        sync = self._ensure_sync()
        sheet = self._sheet()
        world = self._world()
        world._sheet_line = world._font.render(  # noqa: SLF001
            sheet.summary_line(), True, (210, 200, 170)
        )
        if sync.won:
            self.party.set_flag(self.spec.clear_flag)
            if self.spec.id == "doru_combat":
                self.party.quests.complete("church_doru")
                self.party.set_flag("doru_met")
            world._status_msg = f"Победа: {self.spec.title}"
            if sync.xp_gained or sync.gold_cp or sync.loot:
                world._status_msg += f" · +{sync.xp_gained} XP"
        elif getattr(self.ctrl, "fled", False):
            world._status_msg = f"Вы отступили: {self.spec.title} (ещё здесь)."
        else:
            world._status_msg = f"Поражение… Вы отступаете (HP {sheet.hp})."
        world._status_timer = 3.5
        if hasattr(self.host, "_msg"):
            if sync.won:
                self.host._msg = f"Враг повержен: {self.spec.title}."  # noqa: SLF001
            elif getattr(self.ctrl, "fled", False):
                self.host._msg = "Вы отступили. Hazard остался — можно вернуться."  # noqa: SLF001
            else:
                self.host._msg = "Вы едва унесли ноги."  # noqa: SLF001
            self.host._msg_timer = 3.5  # noqa: SLF001
        self.ctrl.vfx.clear()
        return self.host

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if not self.ctrl.handle_event(event):
                continue
            if self.ctrl.request_return:
                return self._finish()
        return None

    def update(self, dt: float) -> Optional[Scene]:
        self.ctrl.update(dt)
        if self.ctrl.engine.is_finished and self._sync is None:
            self._ensure_sync()
        if self.ctrl.request_return:
            return self._finish()
        return None

    def draw(self, surface: pygame.Surface) -> None:
        self.ctrl.draw(surface)
        if self.ctrl.engine.is_finished and self._sync is not None:
            self._draw_reward_panel(surface, self._sync)

    def _draw_reward_panel(self, surface: pygame.Surface, sync: BattleSyncResult) -> None:
        lines = sync.lines or ["Бой окончен"]
        width = 520
        height = 28 + 22 * len(lines)
        panel = pygame.Surface((width, height), pygame.SRCALPHA)
        panel.fill((8, 10, 16, 230))
        x = surface.get_width() // 2 - width // 2 - 80
        y = surface.get_height() // 2 + 40
        surface.blit(panel, (x, y))
        pygame.draw.rect(surface, (160, 40, 48), (x, y, width, height), 1)
        yy = y + 10
        for line in lines:
            surface.blit(self._reward_font.render(line[:70], True, (230, 224, 210)), (x + 16, yy))
            yy += 22
