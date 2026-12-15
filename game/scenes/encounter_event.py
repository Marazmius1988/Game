"""Modal GM event before a random road fight: fight or try to hide."""

from __future__ import annotations

import random
from typing import Optional, Sequence

import pygame

from game import config
from game.gameplay.ability_checks import ability_check
from game.gameplay.encounters import ENCOUNTERS
from game.gameplay.road_encounters import RoadEncounterDef, encounter_spec
from game.gfx.fonts import get_font
from game.scenes.base import Scene


class EncounterEventScene(Scene):
    def __init__(
        self,
        host: Scene,
        definition: RoadEncounterDef,
        *,
        rng: random.Random | None = None,
    ) -> None:
        self.host = host
        self.definition = definition
        self.rng = rng or random.Random()
        self._font = get_font("consolas", 18)
        self._small = get_font("consolas", 14)
        self._msg = ""

    def _world(self):
        return self.host

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        from game.scenes.combat_scene import CombatScene

        for event in events:
            if event.type != pygame.KEYDOWN:
                continue
            if event.key in (pygame.K_1, pygame.K_RETURN):
                return CombatScene(self.host, encounter_spec(self.definition))
            if event.key == pygame.K_2:
                world = self._world()
                sheet = world.player.sheet
                result = ability_check(sheet, "dex", 12, rng=self.rng)
                self._msg = result.detail
                if result.ok:
                    world._status_msg = (  # noqa: SLF001
                        f"Туман принял вас. {self.definition.title} остались позади."
                    )
                    world._status_timer = 4.0  # noqa: SLF001
                    return self.host
                return CombatScene(self.host, encounter_spec(self.definition))
            if event.key == pygame.K_ESCAPE:
                return CombatScene(self.host, encounter_spec(self.definition))
        return None

    def update(self, dt: float) -> Optional[Scene]:
        return None

    def draw(self, surface: pygame.Surface) -> None:
        self.host.draw(surface)
        panel = pygame.Surface((surface.get_width() - 80, 280), pygame.SRCALPHA)
        panel.fill((12, 12, 18, 235))
        surface.blit(panel, (40, surface.get_height() - 320))
        y = surface.get_height() - 300
        surface.blit(
            self._font.render(self.definition.title, True, config.COLOR_ACCENT),
            (60, y),
        )
        y += 36
        for line in _wrap(self._small, self.definition.blurb, surface.get_width() - 140):
            surface.blit(self._small.render(line, True, config.COLOR_TEXT), (60, y))
            y += 20
        y += 12
        surface.blit(
            self._small.render("1. Приготовиться к бою", True, (220, 200, 140)),
            (70, y),
        )
        y += 24
        surface.blit(
            self._small.render(
                "2. Попытаться скрыться в тумане (ЛОВ DC 12)",
                True,
                (220, 200, 140),
            ),
            (70, y),
        )
        y += 28
        if self._msg:
            surface.blit(self._small.render(self._msg, True, (160, 200, 160)), (60, y))


def _wrap(font, text: str, max_w: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    line = ""
    for word in words:
        test = (line + " " + word).strip()
        if font.size(test)[0] > max_w and line:
            lines.append(line)
            line = word
        else:
            line = test
    if line:
        lines.append(line)
    return lines
