"""Boot scene: title → character creation."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game.scenes.base import Scene
from game.scenes.character_create import CharacterCreateScene


class BootScene(Scene):
    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if event.type == pygame.KEYDOWN and event.key in (
                pygame.K_RETURN,
                pygame.K_SPACE,
            ):
                return CharacterCreateScene()
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((16, 18, 24))
        font = pygame.font.SysFont("consolas", 36)
        title = font.render("Game — top-down RPG (prototype)", True, (230, 230, 240))
        hint = pygame.font.SysFont("consolas", 20).render(
            "Enter / Space — создать персонажа", True, (160, 160, 180)
        )
        surface.blit(title, title.get_rect(center=(surface.get_width() // 2, surface.get_height() // 2 - 24)))
        surface.blit(hint, hint.get_rect(center=(surface.get_width() // 2, surface.get_height() // 2 + 24)))
