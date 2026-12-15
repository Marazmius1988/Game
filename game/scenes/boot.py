"""Boot: creeping mist hook → character creation."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game import config
from game.campaign import load_campaign
from game.scenes.base import Scene
from game.scenes.character_create import CharacterCreateScene


class BootScene(Scene):
    def __init__(self) -> None:
        camp = load_campaign()
        self.title = camp.title
        self.setting = camp.setting

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if event.type == pygame.KEYDOWN and event.key in (
                pygame.K_RETURN,
                pygame.K_SPACE,
            ):
                return CharacterCreateScene()
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(config.COLOR_BG)
        # Soft fog bands
        for i in range(6):
            band = pygame.Surface((surface.get_width(), 40), pygame.SRCALPHA)
            band.fill((90, 100, 110, 18 + i * 8))
            surface.blit(band, (0, 120 + i * 50))

        title_font = pygame.font.SysFont("consolas", 40)
        body = pygame.font.SysFont("consolas", 20)
        small = pygame.font.SysFont("consolas", 16)

        title = title_font.render(self.title, True, config.COLOR_TEXT)
        sub = body.render(self.setting, True, config.COLOR_ACCENT)
        story = body.render(
            "Туман наползает на дорогу. За ним — проклятая долина…",
            True,
            config.COLOR_MUTED,
        )
        hint = small.render("Enter / Space — войти в туманы", True, config.COLOR_TEXT)

        cx = surface.get_width() // 2
        cy = surface.get_height() // 2
        surface.blit(title, title.get_rect(center=(cx, cy - 48)))
        surface.blit(sub, sub.get_rect(center=(cx, cy - 8)))
        surface.blit(story, story.get_rect(center=(cx, cy + 36)))
        surface.blit(hint, hint.get_rect(center=(cx, cy + 80)))
