"""Main menu: new game, load/save slots, controls — not story immersion."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game import config
from game.campaign import load_campaign
from game.gameplay import savegame
from game.gfx.fonts import get_font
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
        surface.fill(config.COLOR_BG)
        for i in range(6):
            band = pygame.Surface((surface.get_width(), 40), pygame.SRCALPHA)
            band.fill((90, 100, 110, 18 + i * 8))
            surface.blit(band, (0, 100 + i * 45))

        title_font = get_font("consolas", 40)
        body = get_font("consolas", 20)
        small = get_font("consolas", 16)

        cx = surface.get_width() // 2
        title = title_font.render(self.title, True, config.COLOR_TEXT)
        surface.blit(title, title.get_rect(center=(cx, 70)))
        sub = body.render(self.setting, True, config.COLOR_ACCENT)
        surface.blit(sub, sub.get_rect(center=(cx, 118)))

        menu_title = {
            "root": "Главное меню",
            "load": "Загрузка",
            "save": "Сохранение",
            "controls": "Управление",
        }.get(self.mode, "")
        surface.blit(body.render(menu_title, True, config.COLOR_MUTED), (120, 170))

        y = 210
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
                surface.blit(small.render(line, True, config.COLOR_TEXT), (140, y))
                y += 28
            surface.blit(small.render("> Назад", True, (255, 220, 120)), (140, y + 20))
        else:
            for i, item in enumerate(self.items):
                prefix = ">" if i == self.index else " "
                color = (255, 220, 120) if i == self.index else config.COLOR_TEXT
                surface.blit(small.render(f"{prefix} {item}", True, color), (140, y))
                y += 32

        if self.message:
            surface.blit(small.render(self.message, True, (180, 160, 120)), (120, 520))

        # First screen: explicit Enter / Space
        hint = small.render(
            "Enter / Space — выбрать · ↑↓ — пункт меню · Esc — назад / выход",
            True,
            config.COLOR_TEXT,
        )
        surface.blit(hint, hint.get_rect(center=(cx, surface.get_height() - 36)))
