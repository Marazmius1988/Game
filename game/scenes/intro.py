"""Artistic intro narrated by the Dungeon Master (bottom bar)."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game import config
from game.campaign.intro import IntroPage, build_intro_pages, intro_enabled
from game.gameplay.narrator import draw_gm_bar, gm_name
from game.gfx.fonts import get_font
from game.scenes.base import Scene
from game.scenes.character_create import CharacterCreateScene


class IntroScene(Scene):
    def __init__(self) -> None:
        self.pages: tuple[IntroPage, ...] = build_intro_pages() if intro_enabled() else ()
        self.index = 0
        if not self.pages:
            self.pages = (IntroPage("Проклятье Страда", (), gm="Туман зовёт дальше…"),)

    @property
    def page(self) -> IntroPage:
        return self.pages[self.index]

    def _next(self) -> Optional[Scene]:
        if self.index + 1 >= len(self.pages):
            return CharacterCreateScene()
        self.index += 1
        return None

    def _back(self) -> Optional[Scene]:
        if self.index > 0:
            self.index -= 1
            return None
        from game.scenes.boot import BootScene

        return BootScene()

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if event.type != pygame.KEYDOWN:
                continue
            if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_RIGHT, pygame.K_d):
                return self._next()
            if event.key in (pygame.K_ESCAPE, pygame.K_LEFT, pygame.K_a, pygame.K_BACKSPACE):
                return self._back()
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill(config.COLOR_BG)
        for i in range(8):
            band = pygame.Surface((surface.get_width(), 36), pygame.SRCALPHA)
            band.fill((80, 90, 100, 12 + i * 5))
            surface.blit(band, (0, 60 + i * 50))

        title_font = get_font("consolas", 36)
        body = get_font("consolas", 18)
        small = get_font("consolas", 14)

        cx = surface.get_width() // 2
        title = title_font.render(self.page.title, True, config.COLOR_TEXT)
        surface.blit(title, title.get_rect(center=(cx, 120)))

        # Atmospheric center — short echo lines if present; story lives in GM bar
        y = 200
        if self.page.lines:
            for line in self.page.lines:
                surf = body.render(line, True, config.COLOR_MUTED)
                surface.blit(surf, surf.get_rect(center=(cx, y)))
                y += 32
        else:
            whisper = body.render("…", True, config.COLOR_MUTED)
            surface.blit(whisper, whisper.get_rect(center=(cx, 220)))
            note = small.render(f"Говорит {gm_name()}", True, config.COLOR_ACCENT)
            surface.blit(note, note.get_rect(center=(cx, 260)))

        dots = "· " * (self.index + 1) + "· " * (len(self.pages) - self.index - 1)
        progress = small.render(dots.strip(), True, config.COLOR_ACCENT)
        surface.blit(progress, progress.get_rect(center=(cx, surface.get_height() - 120)))

        draw_gm_bar(surface, None, text=self.page.gm or " ".join(self.page.lines))
