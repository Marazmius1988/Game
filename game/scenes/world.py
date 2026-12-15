"""Overworld / exploration scene (top-down). Stub for movement and map."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game import config
from game.characters.stats import CharacterSheet
from game.entities.player import Player
from game.scenes.base import Scene
from game.world.map import TileMap


class WorldScene(Scene):
    def __init__(self, sheet: CharacterSheet | None = None) -> None:
        self.map = TileMap.placeholder()
        self.player = Player(
            x=config.WINDOW_WIDTH // 2,
            y=config.WINDOW_HEIGHT // 2,
            sheet=sheet,
        )

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                from game.scenes.boot import BootScene

                return BootScene()
        return None

    def update(self, dt: float) -> Optional[Scene]:
        keys = pygame.key.get_pressed()
        self.player.update(dt, keys)
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((30, 40, 35))
        self.map.draw(surface)
        self.player.draw(surface)
        font = pygame.font.SysFont("consolas", 16)
        surface.blit(
            font.render("WASD/Arrows move · Esc — меню", True, (200, 200, 200)),
            (12, 12),
        )
        surface.blit(
            font.render(self.player.sheet.summary_line(), True, (220, 220, 180)),
            (12, 34),
        )
