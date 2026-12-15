"""Top-of-screen initiative tracker for tactical combat UI."""

from __future__ import annotations

from typing import Sequence

import pygame

from combat_engine.engine import CombatEngine
from combat_engine.loader import PLAYER_TEAM
from combat_engine.models import Condition, Entity


INIT_BAR_Y = 4
INIT_BAR_H = 70
CARD_W = 84
CARD_H = 56
CARD_GAP = 6
ROUND_BOX_W = 92
# Leave room for the combat log panel on the right (see renderer.LOG_X).
BAR_RIGHT_MARGIN = 300

COLOR_PANEL = (14, 14, 20, 230)
COLOR_ROUND = (160, 40, 48)
COLOR_HERO_BORDER = (70, 140, 220)
COLOR_ENEMY_BORDER = (200, 60, 60)
COLOR_ACTIVE = (240, 200, 60)
COLOR_TEXT = (230, 224, 210)
COLOR_MUTED = (140, 138, 150)
COLOR_HP = (60, 180, 90)
COLOR_HP_BG = (40, 30, 30)
COLOR_KO = (255, 190, 70)


def short_name(name: str, limit: int = 9) -> str:
    n = name.strip() or "?"
    return n if len(n) <= limit else n[: limit - 1] + "…"


class InitiativeBar:
    """Draws round label + fighter cards; tracks hover hitboxes."""

    def __init__(self) -> None:
        pygame.font.init()
        self.font = pygame.font.SysFont("consolas", 13)
        self.font_sm = pygame.font.SysFont("consolas", 11)
        self.font_lg = pygame.font.SysFont("consolas", 16, bold=True)
        self.card_rects: list[tuple[pygame.Rect, str]] = []  # rect, entity_id

    def hit_test(self, mx: int, my: int) -> str | None:
        for rect, eid in self.card_rects:
            if rect.collidepoint(mx, my):
                return eid
        return None

    def draw(
        self,
        surface: pygame.Surface,
        engine: CombatEngine,
        *,
        hover_entity_id: str | None = None,
    ) -> None:
        self.card_rects = []
        width = max(200, surface.get_width() - BAR_RIGHT_MARGIN)
        bar = pygame.Rect(8, INIT_BAR_Y, width - 8, INIT_BAR_H)
        panel = pygame.Surface((bar.w, bar.h), pygame.SRCALPHA)
        panel.fill(COLOR_PANEL)
        surface.blit(panel, bar.topleft)
        pygame.draw.rect(surface, (60, 55, 70), bar, 1)

        # Round box
        round_rect = pygame.Rect(bar.x + 8, bar.y + 8, ROUND_BOX_W, bar.h - 16)
        pygame.draw.rect(surface, (28, 22, 28), round_rect, border_radius=6)
        pygame.draw.rect(surface, COLOR_ROUND, round_rect, 2, border_radius=6)
        rnd = max(1, int(engine.round_number or 1))
        label = self.font_lg.render(f"РАУНД {rnd}", True, COLOR_TEXT)
        surface.blit(label, label.get_rect(center=round_rect.center))

        queue = engine.initiative_tracker()
        active = engine.current_actor
        active_id = active.id if active is not None else ""

        x = round_rect.right + 14
        y = bar.y + 7
        max_x = bar.right - 10
        for ent in queue:
            if x + CARD_W > max_x:
                break
            rect = pygame.Rect(x, y, CARD_W, CARD_H)
            is_active = ent.id == active_id and ent.is_alive
            hovered = ent.id == hover_entity_id
            self._draw_card(surface, ent, rect, is_active=is_active, hovered=hovered)
            self.card_rects.append((rect, ent.id))
            x += CARD_W + CARD_GAP

    def _draw_card(
        self,
        surface: pygame.Surface,
        ent: Entity,
        rect: pygame.Rect,
        *,
        is_active: bool,
        hovered: bool,
    ) -> None:
        dead = ent.is_permanently_dead
        down = ent.has_condition(Condition.UNCONSCIOUS) and not dead
        hero = ent.team == PLAYER_TEAM
        border = COLOR_HERO_BORDER if hero else COLOR_ENEMY_BORDER
        if is_active:
            border = COLOR_ACTIVE
            rect = rect.move(0, 2)

        bg = (22, 24, 32) if not dead else (18, 16, 18)
        if down:
            bg = (18, 16, 22)
        pygame.draw.rect(surface, bg, rect, border_radius=5)
        width = 3 if is_active else (2 if hovered else 1)
        pygame.draw.rect(surface, border, rect, width, border_radius=5)

        name_col = COLOR_MUTED if dead else COLOR_TEXT
        name = self.font.render(short_name(ent.name), True, name_col)
        surface.blit(name, (rect.x + 5, rect.y + 4))

        init_s = self.font_sm.render(str(int(ent.initiative)), True, COLOR_MUTED)
        surface.blit(init_s, (rect.right - init_s.get_width() - 5, rect.y + 4))

        # HP bar
        bar = pygame.Rect(rect.x + 5, rect.bottom - 12, rect.w - 10, 6)
        pygame.draw.rect(surface, COLOR_HP_BG, bar)
        ratio = 0.0 if dead else max(0.0, min(1.0, (ent.hp or 0) / max(1, ent.max_hp)))
        if ratio > 0:
            pygame.draw.rect(
                surface, COLOR_HP, pygame.Rect(bar.x, bar.y, int(bar.w * ratio), bar.h)
            )

        if down:
            shade = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
            shade.fill((0, 0, 0, 90))
            surface.blit(shade, rect.topleft)
            ko = self.font_sm.render("KO", True, COLOR_KO)
            surface.blit(ko, ko.get_rect(center=(rect.centerx, rect.centery - 2)))
        elif dead:
            dead_lbl = self.font_sm.render("DEAD", True, (160, 60, 60))
            surface.blit(dead_lbl, dead_lbl.get_rect(center=rect.center))


def tooltip_lines(ent: Entity) -> list[str]:
    conds = ", ".join(c.condition.value for c in ent.conditions) or "—"
    hp = 0 if ent.is_permanently_dead else (ent.hp or 0)
    return [
        ent.name,
        f"HP {hp}/{ent.max_hp}  ·  AC {ent.ac}  ·  Init {ent.initiative}",
        f"Состояния: {conds}",
    ]


def draw_tooltip(
    surface: pygame.Surface,
    ent: Entity,
    *,
    font: pygame.font.Font,
    anchor: tuple[int, int],
) -> None:
    lines = tooltip_lines(ent)
    pads = [font.render(line, True, COLOR_TEXT) for line in lines]
    w = max(s.get_width() for s in pads) + 16
    h = sum(s.get_height() for s in pads) + 12
    x = min(anchor[0], surface.get_width() - w - 8)
    y = min(anchor[1], surface.get_height() - h - 8)
    box = pygame.Rect(x, y, w, h)
    panel = pygame.Surface((w, h), pygame.SRCALPHA)
    panel.fill((10, 10, 14, 230))
    surface.blit(panel, box.topleft)
    pygame.draw.rect(surface, (90, 85, 100), box, 1)
    cy = y + 6
    for s in pads:
        surface.blit(s, (x + 8, cy))
        cy += s.get_height() + 2
