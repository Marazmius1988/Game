"""Shared quest journal + inventory + party roster panel (World / Interior)."""

from __future__ import annotations

from typing import Callable

import pygame

from game import config
from game.characters.stats import CharacterSheet
from game.gameplay.items_catalog import get_item
from game.gameplay.party import PartyState


LabelFn = Callable[[str, tuple[int, int, int]], pygame.Surface]

TAB_QUESTS = 0
TAB_INVENTORY = 1
TAB_PARTY = 2
TAB_NAMES = ("Квесты", "Инвентарь", "Отряд")


class JournalPanel:
    """J-panel: quests / inventory / party (Tab or ←/→)."""

    def __init__(self) -> None:
        self.tab = TAB_QUESTS
        self.inv_index = 0
        self.party_index = 0
        self.detail = ""
        self._dismiss_pending = False

    def reset(self) -> None:
        self.tab = TAB_QUESTS
        self.inv_index = 0
        self.party_index = 0
        self.detail = ""
        self._dismiss_pending = False

    def _stack_ids(self, party: PartyState) -> list[str]:
        return list(party.inventory.stacks.keys())

    def _party_members(self, party: PartyState, sheet: CharacterSheet) -> list[CharacterSheet]:
        """Lead first, then companions."""
        return [sheet, *party.companions]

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
        if key == pygame.K_j:
            self.reset()
            return False, ""
        if key == pygame.K_ESCAPE:
            if self.tab == TAB_PARTY and self._dismiss_pending:
                self._dismiss_pending = False
                self.detail = "Отпуск отменён."
                return True, self.detail
            self.reset()
            return False, ""

        # Tab switching
        if key == pygame.K_TAB or key == pygame.K_RIGHT:
            self.tab = (self.tab + 1) % 3
            self.detail = ""
            self._dismiss_pending = False
            return True, ""
        if key == pygame.K_LEFT:
            self.tab = (self.tab - 1) % 3
            self.detail = ""
            self._dismiss_pending = False
            return True, ""

        if self.tab == TAB_QUESTS:
            return True, ""

        if self.tab == TAB_INVENTORY:
            return self._handle_inventory(key, party, sheet)

        return self._handle_party(key, party, sheet)

    def _handle_inventory(
        self, key: int, party: PartyState, sheet: CharacterSheet
    ) -> tuple[bool, str]:
        ids = self._stack_ids(party)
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

    def _handle_party(
        self, key: int, party: PartyState, sheet: CharacterSheet
    ) -> tuple[bool, str]:
        members = self._party_members(party, sheet)
        if not members:
            return True, ""
        if key in (pygame.K_UP, pygame.K_w):
            self.party_index = (self.party_index - 1) % len(members)
            self.detail = ""
            self._dismiss_pending = False
            return True, ""
        if key in (pygame.K_DOWN, pygame.K_s):
            self.party_index = (self.party_index + 1) % len(members)
            self.detail = ""
            self._dismiss_pending = False
            return True, ""
        self.party_index = max(0, min(self.party_index, len(members) - 1))
        target = members[self.party_index]

        if key in (pygame.K_h, pygame.K_e):
            self._dismiss_pending = False
            ok, msg = party.use_healing_potion_on(target)
            self.detail = msg
            return True, msg

        if key == pygame.K_d:
            if self.party_index == 0:
                self.detail = "Лидера отряда отпустить нельзя."
                return True, self.detail
            if not self._dismiss_pending:
                self._dismiss_pending = True
                self.detail = f"Отпустить {target.name}? Ещё раз D — подтвердить, Esc — отмена."
                return True, self.detail
            cid = target.companion_id or ""
            ok, msg = party.remove_companion(cid)
            self._dismiss_pending = False
            self.party_index = min(self.party_index, max(0, len(party.companions)))
            self.detail = msg
            return True, msg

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
        panel = pygame.Surface((640, 500), pygame.SRCALPHA)
        panel.fill((8, 10, 16, 245))
        surface.blit(panel, (70, 50))
        surface.blit(label("Журнал", config.COLOR_ACCENT), (90, 64))

        # Tabs
        tx = 200
        for i, name in enumerate(TAB_NAMES):
            hot = i == self.tab
            color = (230, 210, 150) if hot else config.COLOR_MUTED
            mark = f"[{name}]" if hot else name
            surface.blit(label(mark, color), (tx, 64))
            tx += 110
        surface.blit(label("Tab/←→ — раздел", config.COLOR_MUTED), (520, 64))

        y = 100
        if self.tab == TAB_QUESTS:
            y = self._draw_quests(surface, party, label, y)
        elif self.tab == TAB_INVENTORY:
            y = self._draw_inventory(surface, party, sheet, label, y)
        else:
            y = self._draw_party(surface, party, sheet, label, y)

        if self.detail:
            detail = self.detail if len(self.detail) < 92 else self.detail[:89] + "…"
            surface.blit(label(detail, (210, 200, 170)), (90, 480))
        surface.blit(label("J/Esc — закрыть", config.COLOR_MUTED), (90, 510))

    def _draw_quests(
        self, surface: pygame.Surface, party: PartyState, label: LabelFn, y: int
    ) -> int:
        lines = party.quests.lines()
        if not lines:
            surface.blit(label("Пока нет заданий.", config.COLOR_MUTED), (90, y))
            return y + 24
        for line in lines[:14]:
            surface.blit(label(line[:78], config.COLOR_TEXT), (90, y))
            y += 22
        return y

    def _draw_inventory(
        self,
        surface: pygame.Surface,
        party: PartyState,
        sheet: CharacterSheet,
        label: LabelFn,
        y: int,
    ) -> int:
        surface.blit(
            label("↑↓ выбрать · E осмотреть · Q экипировать", (200, 180, 120)),
            (90, y),
        )
        y += 28
        ids = self._stack_ids(party)
        if self.inv_index >= len(ids):
            self.inv_index = max(0, len(ids) - 1)
        if not ids:
            surface.blit(label("— пусто —", config.COLOR_MUTED), (90, y))
            return y + 22
        for i, item_id in enumerate(ids):
            if y > 450:
                break
            it = get_item(item_id)
            qty = party.inventory.count(item_id)
            mark = ">" if i == self.inv_index else " "
            eq = ""
            if it.type == "weapon" and sheet.equipped_weapon_id == item_id:
                eq = " [экип.]"
            color = (230, 210, 150) if i == self.inv_index else config.COLOR_MUTED
            surface.blit(label(f"{mark} {it.name} x{qty}{eq}", color), (90, y))
            y += 22
        return y

    def _draw_party(
        self,
        surface: pygame.Surface,
        party: PartyState,
        sheet: CharacterSheet,
        label: LabelFn,
        y: int,
    ) -> int:
        surface.blit(
            label(
                "↑↓ выбрать · H/E зелье · D отпустить спутника (повтор — да)",
                (200, 180, 120),
            ),
            (90, y),
        )
        y += 28
        members = self._party_members(party, sheet)
        if self.party_index >= len(members):
            self.party_index = max(0, len(members) - 1)
        potions = party.inventory.count("potion_healing")
        surface.blit(
            label(f"Зелий лечения в инвентаре: {potions}", config.COLOR_MUTED),
            (90, y),
        )
        y += 26

        for i, mem in enumerate(members):
            if y > 430:
                break
            selected = i == self.party_index
            color = (230, 210, 150) if selected else config.COLOR_MUTED
            role = "★ лидер" if i == 0 else "· спутник"
            race = mem.race_name or mem.race_id or "?"
            klass = mem.class_name or mem.class_id or "?"
            mark = ">" if selected else " "
            surface.blit(
                label(
                    f"{mark} {role} {mem.name} — {race} {klass} ур.{mem.level}",
                    color,
                ),
                (90, y),
            )
            y += 20
            if selected:
                ab = mem.abilities
                weapon = mem.equipped_weapon_id or "—"
                try:
                    if mem.equipped_weapon_id:
                        weapon = get_item(mem.equipped_weapon_id).name
                except KeyError:
                    pass
                surface.blit(
                    label(
                        f"   HP {mem.hp}/{mem.max_hp}  AC {mem.armor_class}  оружие: {weapon}",
                        config.COLOR_TEXT,
                    ),
                    (90, y),
                )
                y += 20
                surface.blit(
                    label(
                        f"   STR {ab.str}  DEX {ab.dex}  CON {ab.con}  "
                        f"INT {ab.int}  WIS {ab.wis}  CHA {ab.cha}",
                        config.COLOR_TEXT,
                    ),
                    (90, y),
                )
                y += 24
            else:
                surface.blit(
                    label(f"   HP {mem.hp}/{mem.max_hp}  AC {mem.armor_class}", color),
                    (90, y),
                )
                y += 22
        return y
