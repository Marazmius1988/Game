"""Character creation: choose race, then class (travelers into Barovia)."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game.characters.builder import build_from_defs
from game.characters.catalog import ClassDef, RaceDef, load_playable_classes, load_playable_races
from game.gfx.fonts import get_font
from game.gfx.menu_chrome import (
    GOLD,
    GOLD_DIM,
    GOLD_HOT,
    MENU_LEFT_X,
    blit_menu_backdrop,
    menu_item_color,
    render_outlined_text,
)
from game.gfx.race_models import get_race_model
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
        self.races: tuple[RaceDef, ...] = load_playable_races()
        self.classes: tuple[ClassDef, ...] = load_playable_classes()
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
            if event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_UP, pygame.K_w):
                self._move(-1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d, pygame.K_DOWN, pygame.K_s):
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
            elif pygame.K_1 <= event.key <= pygame.K_9:
                index = event.key - pygame.K_1
                if self.step == 0 and index < len(self.races):
                    self.race_index = index
                elif self.step == 1 and index < len(self.classes):
                    self.class_index = index
        return None

    def draw(self, surface: pygame.Surface) -> None:
        blit_menu_backdrop(surface)
        title_font = get_font("consolas", 32)
        body = get_font("consolas", 20)
        small = get_font("consolas", 16)
        lx = MENU_LEFT_X

        if self.step == 0:
            title = "Кто ты в туманах? — раса"
            options = self.races
            index = self.race_index
            detail = self.selected_race.description
            bonus_text = self._format_bonuses(self.selected_race.ability_bonuses)
        else:
            title = "Чем держишься против тьмы? — класс"
            options = self.classes
            index = self.class_index
            detail = self.selected_class.description
            bonus_text = (
                f"Кость хитов: d{self.selected_class.hit_die}  ·  "
                f"Атака: {ABILITY_LABELS.get(self.selected_class.attack_ability, self.selected_class.attack_ability)}"
            )

        surface.blit(
            render_outlined_text(title_font, title, fill=GOLD, outline_width=3),
            (lx, 40),
        )
        surface.blit(
            render_outlined_text(
                small,
                "Чужак, затянутый в Баровию. ←→ / WASD · 1-9 · Enter · Esc",
                fill=GOLD_DIM,
                outline_width=2,
            ),
            (lx, 84),
        )

        y = 130
        for i, option in enumerate(options):
            selected = i == index
            prefix = "▶" if selected else " "
            color = menu_item_color(selected=selected)
            surface.blit(
                render_outlined_text(
                    body, f"{prefix} {i + 1}. {option.name}", fill=color, outline_width=2
                ),
                (lx + 16, y),
            )
            y += 28

        surface.blit(
            render_outlined_text(body, detail, fill=GOLD, outline_width=2),
            (lx, 340),
        )
        surface.blit(
            render_outlined_text(small, bonus_text, fill=GOLD_DIM, outline_width=2),
            (lx, 380),
        )

        # Side-view model preview (race + class gear)
        class_id = self.selected_class.id if self.step == 1 else "warrior"
        model = get_race_model(self.selected_race.id, scale=5, class_id=class_id)
        preview_frame = model.frame(facing_right=True, moving=False, phase=0.0)
        panel = pygame.Rect(surface.get_width() - 280, 120, 220, 280)
        panel_bg = pygame.Surface(panel.size, pygame.SRCALPHA)
        panel_bg.fill((8, 10, 18, 200))
        surface.blit(panel_bg, panel.topleft)
        pygame.draw.rect(surface, GOLD_DIM, panel, 1, border_radius=8)
        surface.blit(
            render_outlined_text(small, "Вид сбоку", fill=GOLD_DIM, outline_width=2),
            (panel.x + 16, panel.y + 12),
        )
        surface.blit(
            preview_frame,
            preview_frame.get_rect(center=(panel.centerx, panel.centery + 10)),
        )
        name_surf = render_outlined_text(
            small, self.selected_race.name, fill=GOLD, outline_width=2
        )
        surface.blit(
            name_surf,
            name_surf.get_rect(centerx=panel.centerx, bottom=panel.bottom - 16),
        )

        if self.step == 1:
            preview = build_from_defs(self.selected_race, self.selected_class)
            scores = preview.abilities.as_dict()
            score_line = "  ".join(
                f"{ABILITY_LABELS[k]} {scores[k]}" for k in ("str", "dex", "con", "int", "wis", "cha")
            )
            surface.blit(
                render_outlined_text(
                    small,
                    f"Превью: {preview.summary_line()}",
                    fill=GOLD_HOT,
                    outline_width=2,
                ),
                (lx, 420),
            )
            surface.blit(
                render_outlined_text(small, score_line, fill=GOLD_DIM, outline_width=2),
                (lx, 450),
            )

    @staticmethod
    def _format_bonuses(bonuses: dict[str, int]) -> str:
        if not bonuses:
            return "Бонусы: —"
        parts = [f"{ABILITY_LABELS.get(k, k)} +{v}" for k, v in bonuses.items() if v]
        return "Бонусы: " + ", ".join(parts)
