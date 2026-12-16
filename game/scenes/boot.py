"""Main menu: new game, load/save slots, controls — not story immersion."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game.campaign import load_campaign
from game.gameplay import savegame
from game.gfx.fonts import get_font
from game.gfx.menu_chrome import (
    MENU_LEFT_X,
    MENU_TOP_Y,
    GOLD,
    GOLD_DIM,
    blit_menu_backdrop,
    menu_item_color,
    render_outlined_text,
)
from game.scenes.base import Scene


class BootScene(Scene):
    """Start menu (technical). Story immersion lives in IntroScene."""

    def __init__(self) -> None:
        camp = load_campaign()
        self.title = camp.title
        self.setting = "Баровия"
        self.mode = "root"  # root | load | save | controls
        self.index = 0
        self.message = ""
        self._rebuild_items()

    def _rebuild_items(self) -> None:
        if self.mode == "root":
            self.items = ["Новая игра", "Загрузить", "Сохранить", "Управление", "Выход"]
        elif self.mode in ("load", "save"):
            self.items = [s["label"] for s in savegame.list_slots()] + ["Назад"]
        else:
            self.items = ["Назад"]
        self.index = min(self.index, max(0, len(self.items) - 1))

    def _activate(self) -> Optional[Scene]:
        if self.mode == "root":
            choice = self.items[self.index]
            if choice == "Новая игра":
                from game.scenes.intro import IntroScene

                return IntroScene()
            if choice == "Загрузить":
                self.mode = "load"
                self.index = 0
                self.message = ""
                self._rebuild_items()
                return None
            if choice == "Сохранить":
                self.mode = "save"
                self.index = 0
                self.message = "Сохранение доступно из игры (Esc → меню паузы)."
                self._rebuild_items()
                return None
            if choice == "Управление":
                self.mode = "controls"
                self.index = 0
                self.message = ""
                self._rebuild_items()
                return None
            if choice == "Выход":
                pygame.event.post(pygame.event.Event(pygame.QUIT))
                return None
        elif self.mode == "load":
            if self.index >= savegame.SLOT_COUNT:
                self.mode = "root"
                self.index = 0
                self.message = ""
                self._rebuild_items()
                return None
            slot = self.index + 1
            data = savegame.load_game(slot)
            if data is None:
                self.message = f"Слот {slot} пуст."
                return None
            from game.scenes.world import WorldScene

            world = WorldScene.from_save(data)
            return world
        elif self.mode == "save":
            if self.index >= savegame.SLOT_COUNT:
                self.mode = "root"
                self.index = 0
                self._rebuild_items()
                return None
            self.message = "Сначала начните игру — сохранение на паузе (Esc)."
            return None
        else:
            self.mode = "root"
            self.index = 0
            self.message = ""
            self._rebuild_items()
        return None

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if event.type != pygame.KEYDOWN:
                continue
            if event.key in (pygame.K_UP, pygame.K_w):
                self.index = (self.index - 1) % len(self.items)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.index = (self.index + 1) % len(self.items)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return self._activate()
            elif event.key == pygame.K_ESCAPE:
                if self.mode != "root":
                    self.mode = "root"
                    self.index = 0
                    self.message = ""
                    self._rebuild_items()
                else:
                    pygame.event.post(pygame.event.Event(pygame.QUIT))
        return None

    def draw(self, surface: pygame.Surface) -> None:
        blit_menu_backdrop(surface)

        title_font = get_font("consolas", 42)
        body = get_font("consolas", 22)
        small = get_font("consolas", 18)
        lx = MENU_LEFT_X
        y = MENU_TOP_Y

        title = render_outlined_text(title_font, self.title, fill=GOLD, outline_width=3)
        surface.blit(title, (lx, y))
        y += title.get_height() + 8
        sub = render_outlined_text(body, self.setting, fill=GOLD_DIM, outline_width=2)
        surface.blit(sub, (lx, y))
        y += sub.get_height() + 28

        # Root has no section label; submenus keep a short heading
        if self.mode != "root":
            menu_title = {
                "load": "Загрузка",
                "save": "Сохранение",
                "controls": "Управление",
            }.get(self.mode, "")
            if menu_title:
                section = render_outlined_text(body, menu_title, fill=GOLD_DIM, outline_width=2)
                surface.blit(section, (lx, y))
                y += section.get_height() + 18

        if self.mode == "controls":
            controls = [
                "WASD — ходьба",
                "E — войти / говорить / осмотреть / взять",
                "J — журнал заданий",
                "1–9 — ответы в диалоге",
                "Esc — пауза / назад",
                "Enter / Space — подтвердить в меню",
            ]
            for line in controls:
                glyph = render_outlined_text(small, line, fill=GOLD, outline_width=2)
                surface.blit(glyph, (lx + 8, y))
                y += glyph.get_height() + 6
            y += 12
            back = render_outlined_text(
                small, "> Назад", fill=menu_item_color(selected=True), outline_width=2
            )
            surface.blit(back, (lx + 8, y))
        else:
            for i, item in enumerate(self.items):
                selected = i == self.index
                prefix = "▶ " if selected else "  "
                color = menu_item_color(selected=selected)
                glyph = render_outlined_text(
                    small, f"{prefix}{item}", fill=color, outline_width=2
                )
                surface.blit(glyph, (lx + 8, y))
                y += glyph.get_height() + 10

        if self.message:
            msg = render_outlined_text(small, self.message, fill=GOLD_DIM, outline_width=2)
            surface.blit(msg, (lx, min(y + 24, surface.get_height() - 100)))

        hint = render_outlined_text(
            small,
            "Enter / Space — выбрать · ↑↓ — пункт · Esc — назад",
            fill=GOLD_DIM,
            outline_width=2,
        )
        surface.blit(hint, (lx, surface.get_height() - 48))
