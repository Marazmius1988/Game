"""Battle SETUP screen: pick party, enemies, and map."""

from __future__ import annotations

from typing import Any

import pygame

from combat_engine.loader import ContentLibrary, ENEMY_TEAM, PLAYER_TEAM
from ui_pygame.renderer import (
    COLOR_ACCENT,
    COLOR_ACTIVE,
    COLOR_BG,
    COLOR_BTN,
    COLOR_BTN_HOT,
    COLOR_GRID,
    COLOR_GRID_LINE,
    COLOR_MUTED,
    COLOR_PANEL,
    COLOR_TEXT,
    COLOR_WALL,
    WINDOW_H,
    WINDOW_W,
)


class SetupScreen:
    MAX_HEROES = 4
    MAX_MONSTERS = 6

    def __init__(self, library: ContentLibrary | None = None) -> None:
        self.lib = library or ContentLibrary()
        self.font = pygame.font.SysFont("consolas", 16)
        self.font_sm = pygame.font.SysFont("consolas", 13)
        self.font_lg = pygame.font.SysFont("consolas", 22)
        self.hero_ids = list(self.lib.heroes().keys())
        self.monster_ids = list(self.lib.monsters().keys())
        self.map_ids = list(self.lib.maps.keys())
        self.party: list[str] = [self.hero_ids[0], self.hero_ids[1]] if len(self.hero_ids) >= 2 else list(self.hero_ids[:1])
        self.enemies: list[str] = [self.monster_ids[0], self.monster_ids[0]] if self.monster_ids else []
        self.map_index = 0
        self.fight_rect = pygame.Rect(0, 0, 0, 0)
        self._hitboxes: list[tuple[pygame.Rect, str, Any]] = []

    @property
    def selected_map_id(self) -> str:
        return self.map_ids[self.map_index % len(self.map_ids)]

    def can_start(self) -> bool:
        mid = self.selected_map_id
        m = self.lib.maps[mid]
        return (
            1 <= len(self.party) <= self.MAX_HEROES
            and 1 <= len(self.enemies) <= self.MAX_MONSTERS
            and len(self.party) <= len(m["hero_spawns"])
            and len(self.enemies) <= len(m["enemy_spawns"])
        )

    def build_kwargs(self) -> dict[str, Any]:
        return {
            "map_id": self.selected_map_id,
            "hero_ids": list(self.party),
            "monster_ids": list(self.enemies),
        }

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """
        Returns:
          None — stay on setup
          "quit" — exit app
          "start" — begin battle
        """
        if event.type == pygame.QUIT:
            return "quit"
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "quit"
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.can_start():
                return "start"
            if event.key == pygame.K_LEFT:
                self.map_index = (self.map_index - 1) % len(self.map_ids)
            elif event.key == pygame.K_RIGHT:
                self.map_index = (self.map_index + 1) % len(self.map_ids)
            return None
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return self._click(event.pos)
        return None

    def _click(self, pos: tuple[int, int]) -> str | None:
        if self.fight_rect.collidepoint(pos) and self.can_start():
            return "start"
        for rect, kind, payload in self._hitboxes:
            if not rect.collidepoint(pos):
                continue
            if kind == "hero_add":
                if len(self.party) < self.MAX_HEROES:
                    self.party.append(payload)
            elif kind == "hero_remove":
                if payload in self.party and len(self.party) > 1:
                    self.party.remove(payload)
            elif kind == "mon_add":
                if len(self.enemies) < self.MAX_MONSTERS:
                    self.enemies.append(payload)
            elif kind == "mon_remove":
                if payload in self.enemies and len(self.enemies) > 1:
                    self.enemies.remove(payload)
            elif kind == "map_prev":
                self.map_index = (self.map_index - 1) % len(self.map_ids)
            elif kind == "map_next":
                self.map_index = (self.map_index + 1) % len(self.map_ids)
            break
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(COLOR_BG)
        self._hitboxes.clear()
        title = self.font_lg.render("Конструктор боя", True, COLOR_ACCENT)
        surface.blit(title, (36, 18))

        self._draw_column(
            surface,
            x=24,
            title=f"Отряд героев ({len(self.party)}/{self.MAX_HEROES})",
            templates=self.lib.heroes(),
            selected=self.party,
            add_kind="hero_add",
            rem_kind="hero_remove",
            accent=(70, 130, 220),
        )
        self._draw_column(
            surface,
            x=430,
            title=f"Противники ({len(self.enemies)}/{self.MAX_MONSTERS})",
            templates=self.lib.monsters(),
            selected=self.enemies,
            add_kind="mon_add",
            rem_kind="mon_remove",
            accent=(190, 55, 55),
        )
        self._draw_map_panel(surface, x=840)
        self._draw_footer(surface)

    def _draw_column(
        self,
        surface: pygame.Surface,
        *,
        x: int,
        title: str,
        templates: dict[str, dict[str, Any]],
        selected: list[str],
        add_kind: str,
        rem_kind: str,
        accent: tuple[int, int, int],
    ) -> None:
        panel = pygame.Rect(x, 56, 390, 520)
        pygame.draw.rect(surface, COLOR_PANEL, panel)
        pygame.draw.rect(surface, accent, panel, 1)
        surface.blit(self.font.render(title, True, COLOR_TEXT), (x + 12, 66))

        # Selected roster chips
        y = 96
        surface.blit(self.font_sm.render("В отряде:", True, COLOR_MUTED), (x + 12, y))
        y += 22
        counts: dict[str, int] = {}
        for tid in selected:
            counts[tid] = counts.get(tid, 0) + 1
        for tid, n in counts.items():
            name = templates[tid]["name"]
            chip = self.font_sm.render(f"{name} ×{n}", True, COLOR_TEXT)
            surface.blit(chip, (x + 12, y))
            y += 18

        y = 180
        for tid, tmpl in templates.items():
            row = pygame.Rect(x + 10, y, 370, 72)
            pygame.draw.rect(surface, COLOR_GRID, row, border_radius=4)
            pygame.draw.rect(surface, (60, 58, 70), row, 1, border_radius=4)
            weapons = ", ".join(
                self.lib.actions[a].name for a in tmpl["actions"][:3] if a in self.lib.actions
            )
            line1 = f"{tmpl['name']}  HP {tmpl['max_hp']}  AC {tmpl['ac']}"
            line2 = weapons
            surface.blit(self.font.render(line1, True, COLOR_TEXT), (row.x + 10, row.y + 10))
            surface.blit(self.font_sm.render(line2, True, COLOR_MUTED), (row.x + 10, row.y + 34))
            desc = str(tmpl.get("description", ""))[:42]
            surface.blit(self.font_sm.render(desc, True, COLOR_MUTED), (row.x + 10, row.y + 50))

            plus = pygame.Rect(row.right - 70, row.y + 20, 28, 28)
            minus = pygame.Rect(row.right - 36, row.y + 20, 28, 28)
            pygame.draw.rect(surface, COLOR_BTN, plus, border_radius=4)
            pygame.draw.rect(surface, COLOR_BTN, minus, border_radius=4)
            surface.blit(self.font.render("+", True, COLOR_TEXT), plus.move(8, 2))
            surface.blit(self.font.render("-", True, COLOR_TEXT), minus.move(8, 2))
            self._hitboxes.append((plus, add_kind, tid))
            self._hitboxes.append((minus, rem_kind, tid))
            y += 80

    def _draw_map_panel(self, surface: pygame.Surface, *, x: int) -> None:
        panel = pygame.Rect(x, 56, 410, 520)
        pygame.draw.rect(surface, COLOR_PANEL, panel)
        pygame.draw.rect(surface, COLOR_ACCENT, panel, 1)
        mid = self.selected_map_id
        m = self.lib.maps[mid]
        surface.blit(self.font.render("Карта", True, COLOR_TEXT), (x + 12, 66))
        surface.blit(self.font_lg.render(str(m["name"]), True, COLOR_ACTIVE), (x + 12, 96))
        surface.blit(
            self.font_sm.render(str(m.get("description", "")), True, COLOR_MUTED),
            (x + 12, 128),
        )

        prev = pygame.Rect(x + 12, 160, 36, 28)
        nxt = pygame.Rect(x + 56, 160, 36, 28)
        pygame.draw.rect(surface, COLOR_BTN, prev, border_radius=4)
        pygame.draw.rect(surface, COLOR_BTN, nxt, border_radius=4)
        surface.blit(self.font.render("<", True, COLOR_TEXT), prev.move(12, 2))
        surface.blit(self.font.render(">", True, COLOR_TEXT), nxt.move(12, 2))
        self._hitboxes.append((prev, "map_prev", None))
        self._hitboxes.append((nxt, "map_next", None))
        surface.blit(
            self.font_sm.render(f"{self.map_index + 1}/{len(self.map_ids)}  ←/→", True, COLOR_MUTED),
            (x + 110, 166),
        )

        # Mini map
        cell = 28
        ox, oy = x + 40, 220
        w, h = int(m["width"]), int(m["height"])
        obstacles = {tuple(p) for p in m["obstacles"]}
        hero_spawns = {tuple(p) for p in m["hero_spawns"]}
        enemy_spawns = {tuple(p) for p in m["enemy_spawns"]}
        board = pygame.Rect(ox, oy, w * cell, h * cell)
        pygame.draw.rect(surface, COLOR_GRID, board)
        for yy in range(h):
            for xx in range(w):
                r = pygame.Rect(ox + xx * cell, oy + yy * cell, cell, cell)
                pos = (xx, yy)
                if pos in obstacles:
                    pygame.draw.rect(surface, COLOR_WALL, r.inflate(-2, -2))
                else:
                    pygame.draw.rect(surface, COLOR_GRID_LINE, r, 1)
                if pos in hero_spawns:
                    pygame.draw.circle(surface, (70, 130, 220), r.center, 5)
                if pos in enemy_spawns:
                    pygame.draw.circle(surface, (190, 55, 55), r.center, 5)

        surface.blit(
            self.font_sm.render("● герои   ● враги   блоки — стены", True, COLOR_MUTED),
            (x + 40, oy + h * cell + 12),
        )

    def _draw_footer(self, surface: pygame.Surface) -> None:
        self.fight_rect.update(WINDOW_W // 2 - 120, WINDOW_H - 70, 240, 44)
        ready = self.can_start()
        color = COLOR_BTN_HOT if ready else (40, 38, 48)
        pygame.draw.rect(surface, color, self.fight_rect, border_radius=6)
        pygame.draw.rect(
            surface, COLOR_ACTIVE if ready else COLOR_MUTED, self.fight_rect, 2, border_radius=6
        )
        label = self.font_lg.render("В БОЙ! (Enter)", True, COLOR_TEXT if ready else COLOR_MUTED)
        surface.blit(label, label.get_rect(center=self.fight_rect.center))
        hint = self.font_sm.render(
            f"Команды: {PLAYER_TEAM} vs {ENEMY_TEAM}  ·  Esc — выход",
            True,
            COLOR_MUTED,
        )
        surface.blit(hint, (36, WINDOW_H - 28))
