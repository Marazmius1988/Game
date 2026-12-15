"""Character creation: choose race, then class."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game.characters.builder import build_from_defs
from game.characters.catalog import ClassDef, RaceDef, load_classes, load_races
from game.scenes.base import Scene
from game.scenes.world import WorldScene


ABILITY_LABELS = {
    "str": "СИЛ",
    "dex": "ЛОВ",
    "con": "ТЕЛ",
    "int": "ИНТ",
    "wis": "МУД",
    "cha": "ХАР",
}


class CharacterCreateScene(Scene):
    def __init__(self) -> None:
        self.races: tuple[RaceDef, ...] = load_races()
        self.classes: tuple[ClassDef, ...] = load_classes()
        self.step = 0  # 0 = race, 1 = class
        self.race_index = 0
        self.class_index = 0

    @property
    def selected_race(self) -> RaceDef:
        return self.races[self.race_index]

    @property
    def selected_class(self) -> ClassDef:
        return self.classes[self.class_index]

    def _move(self, delta: int) -> None:
        if self.step == 0:
            self.race_index = (self.race_index + delta) % len(self.races)
        else:
            self.class_index = (self.class_index + delta) % len(self.classes)

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if event.type != pygame.KEYDOWN:
                continue
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self._move(-1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self._move(1)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self._move(-1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._move(1)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.step == 0:
                    self.step = 1
                else:
                    sheet = build_from_defs(self.selected_race, self.selected_class)
                    return WorldScene(sheet=sheet)
            elif event.key == pygame.K_ESCAPE:
                if self.step == 1:
                    self.step = 0
                else:
                    from game.scenes.boot import BootScene

                    return BootScene()
            elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                index = event.key - pygame.K_1
                if self.step == 0 and index < len(self.races):
                    self.race_index = index
                elif self.step == 1 and index < len(self.classes):
                    self.class_index = index
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((14, 16, 22))
        title_font = pygame.font.SysFont("consolas", 32)
        body = pygame.font.SysFont("consolas", 20)
        small = pygame.font.SysFont("consolas", 16)

        if self.step == 0:
            title = "Выбор расы"
            options = self.races
            index = self.race_index
            detail = self.selected_race.description
            bonus_text = self._format_bonuses(self.selected_race.ability_bonuses)
        else:
            title = "Выбор класса"
            options = self.classes
            index = self.class_index
            detail = self.selected_class.description
            bonus_text = (
                f"Кость хитов: d{self.selected_class.hit_die}  ·  "
                f"Атака: {ABILITY_LABELS.get(self.selected_class.attack_ability, self.selected_class.attack_ability)}"
            )

        surface.blit(
            title_font.render(title, True, (230, 230, 240)),
            (64, 48),
        )
        surface.blit(
            small.render("←→ / WASD — выбор · 1-3 — сразу · Enter — далее · Esc — назад", True, (140, 140, 160)),
            (64, 92),
        )

        y = 150
        for i, option in enumerate(options):
            selected = i == index
            prefix = ">" if selected else " "
            color = (255, 220, 120) if selected else (180, 180, 195)
            label = f"{prefix} {i + 1}. {option.name}"
            surface.blit(body.render(label, True, color), (80, y))
            y += 36

        surface.blit(body.render(detail, True, (200, 200, 210)), (64, 320))
        surface.blit(small.render(bonus_text, True, (160, 190, 160)), (64, 360))

        if self.step == 1:
            preview = build_from_defs(self.selected_race, self.selected_class)
            scores = preview.abilities.as_dict()
            score_line = "  ".join(
                f"{ABILITY_LABELS[k]} {scores[k]}" for k in ("str", "dex", "con", "int", "wis", "cha")
            )
            surface.blit(small.render(f"Превью: {preview.summary_line()}", True, (170, 200, 230)), (64, 420))
            surface.blit(small.render(score_line, True, (150, 160, 180)), (64, 450))

    @staticmethod
    def _format_bonuses(bonuses: dict[str, int]) -> str:
        if not bonuses:
            return "Бонусы: —"
        parts = [
            f"{ABILITY_LABELS.get(key, key)} +{value}"
            for key, value in bonuses.items()
            if value
        ]
        return "Бонусы: " + ", ".join(parts)
