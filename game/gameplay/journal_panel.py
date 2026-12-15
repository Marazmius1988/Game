"""Shared quest journal + interactive inventory panel (World / Interior)."""

from __future__ import annotations

from typing import Callable

import pygame

from game import config
from game.characters.stats import CharacterSheet
from game.gameplay.items_catalog import get_item
from game.gameplay.party import PartyState


LabelFn = Callable[[str, tuple[int, int, int]], pygame.Surface]


class JournalPanel:
    """J-panel: quest list + selectable inventory (examine / equip)."""

    def __init__(self) -> None:
        self.inv_index = 0
        self.detail = ""

    def reset(self) -> None:
        self.inv_index = 0
        self.detail = ""

    def _stack_ids(self, party: PartyState) -> list[str]:
        return list(party.inventory.stacks.keys())

    def handle_key(
        self,
        key: int,
        party: PartyState,
        sheet: CharacterSheet,
    ) -> tuple[bool, str]:
        """
        Handle a key while the panel is open.
        Returns (keep_open, status_message).
        """
        ids = self._stack_ids(party)
        if key == pygame.K_ESCAPE or key == pygame.K_j:
            self.reset()
            return False, ""
        if not ids:
            return True, "Инвентарь пуст."
        if key in (pygame.K_UP, pygame.K_w):
            self.inv_index = (self.inv_index - 1) % len(ids)
            self.detail = ""
            return True, ""
        if key in (pygame.K_DOWN, pygame.K_s):
            self.inv_index = (self.inv_index + 1) % len(ids)
            self.detail = ""
            return True, ""
        self.inv_index = max(0, min(self.inv_index, len(ids) - 1))
        item_id = ids[self.inv_index]
        if key in (pygame.K_RETURN, pygame.K_e):
            return True, self._examine(item_id)
        if key == pygame.K_q:
            return True, self._equip(item_id, sheet)
        return True, ""

    def _examine(self, item_id: str) -> str:
        it = get_item(item_id)
        text = it.notes.strip() or "Обычный предмет без особых пометок."
        self.detail = f"{it.name}: {text}"
        return self.detail

    def _equip(self, item_id: str, sheet: CharacterSheet) -> str:
        it = get_item(item_id)
        if it.type != "weapon":
            self.detail = f"{it.name} нельзя экипировать как оружие."
            return self.detail
        sheet.equipped_weapon_id = item_id
        self.detail = f"Экипировано: {it.name}."
        return self.detail

    def draw(
        self,
        surface: pygame.Surface,
        party: PartyState,
        sheet: CharacterSheet,
        label: LabelFn,
    ) -> None:
        panel = pygame.Surface((620, 460), pygame.SRCALPHA)
        panel.fill((8, 10, 16, 245))
        surface.blit(panel, (80, 60))
        surface.blit(label("Журнал и инвентарь", config.COLOR_ACCENT), (100, 76))

        y = 110
        lines = party.quests.lines()
        if not lines:
            surface.blit(label("Пока нет заданий.", config.COLOR_MUTED), (100, y))
            y += 24
        for line in lines[:6]:
            surface.blit(label(line[:72], config.COLOR_TEXT), (100, y))
            y += 22

        y += 10
        surface.blit(label("Инвентарь (↑↓ выбрать · E осмотреть · Q экипировать)", (200, 180, 120)), (100, y))
        y += 26

        ids = self._stack_ids(party)
        if self.inv_index >= len(ids):
            self.inv_index = max(0, len(ids) - 1)
        if not ids:
            surface.blit(label("— пусто —", config.COLOR_MUTED), (100, y))
        else:
            for i, item_id in enumerate(ids):
                if y > 420:
                    break
                it = get_item(item_id)
                qty = party.inventory.count(item_id)
                mark = ">" if i == self.inv_index else " "
                eq = ""
                if it.type == "weapon" and sheet.equipped_weapon_id == item_id:
                    eq = " [экип.]"
                color = (230, 210, 150) if i == self.inv_index else config.COLOR_MUTED
                surface.blit(label(f"{mark} {it.name} x{qty}{eq}", color), (100, y))
                y += 22

        if self.detail:
            # wrap-ish single block at bottom
            detail = self.detail if len(self.detail) < 90 else self.detail[:87] + "…"
            surface.blit(label(detail, (210, 200, 170)), (100, 440))
        surface.blit(label("J/Esc — закрыть", config.COLOR_MUTED), (100, 480))
