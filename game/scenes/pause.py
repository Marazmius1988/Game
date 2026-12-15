"""In-game pause: resume, save, load, main menu."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Sequence

import pygame

from game import config
from game.gameplay import savegame
from game.gfx.fonts import get_font
from game.scenes.base import Scene

if TYPE_CHECKING:
    from game.scenes.world import WorldScene


class PauseScene(Scene):
    def __init__(self, world: "WorldScene") -> None:
        self.world = world
        self.mode = "root"
        self.index = 0
        self.message = ""
        self._rebuild()

    def _rebuild(self) -> None:
        if self.mode == "root":
            self.items = ["Продолжить", "Сохранить", "Загрузить", "В главное меню"]
        else:
            self.items = [s["label"] for s in savegame.list_slots()] + ["Назад"]
        self.index = min(self.index, max(0, len(self.items) - 1))

    def _activate(self) -> Optional[Scene]:
        if self.mode == "root":
            choice = self.items[self.index]
            if choice == "Продолжить":
                return self.world
            if choice == "Сохранить":
                self.mode = "save"
                self.index = 0
                self.message = ""
                self._rebuild()
                return None
            if choice == "Загрузить":
                self.mode = "load"
                self.index = 0
                self.message = ""
                self._rebuild()
                return None
            if choice == "В главное меню":
                from game.scenes.boot import BootScene

                return BootScene()
        elif self.mode == "save":
            if self.index >= savegame.SLOT_COUNT:
                self.mode = "root"
                self.index = 0
                self._rebuild()
                return None
            slot = self.index + 1
            self.message = savegame.save_game(
                slot,
                campaign=self.world.campaign,
                party=self.world.party,
                sheet=self.world.player.sheet,
                player_x=self.world.player.x,
                player_y=self.world.player.y,
                map_id=self.world.map.map_id,
            )
            return None
        else:
            if self.index >= savegame.SLOT_COUNT:
                self.mode = "root"
                self.index = 0
                self._rebuild()
                return None
            slot = self.index + 1
            data = savegame.load_game(slot)
            if data is None:
                self.message = f"Слот {slot} пуст."
                return None
            from game.scenes.world import WorldScene

            return WorldScene.from_save(data)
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
                    self._rebuild()
                else:
                    return self.world
        return None

    def update(self, dt: float) -> Optional[Scene]:
        return None

    def draw(self, surface: pygame.Surface) -> None:
        self.world.draw(surface)
        panel = pygame.Surface((420, 360), pygame.SRCALPHA)
        panel.fill((10, 10, 16, 235))
        surface.blit(panel, (430, 140))
        font = get_font("consolas", 20)
        small = get_font("consolas", 16)
        surface.blit(font.render("Пауза", True, config.COLOR_ACCENT), (460, 160))
        y = 210
        for i, item in enumerate(self.items):
            prefix = ">" if i == self.index else " "
            color = (255, 220, 120) if i == self.index else config.COLOR_TEXT
            surface.blit(small.render(f"{prefix} {item}", True, color), (460, y))
            y += 32
        if self.message:
            surface.blit(small.render(self.message, True, (180, 200, 160)), (460, 460))
        surface.blit(
            small.render("Enter / Space — выбрать · Esc — назад", True, config.COLOR_MUTED),
            (460, 490),
        )
