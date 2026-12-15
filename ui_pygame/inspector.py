"""Right-click unit inspector card for tactical combat."""

from __future__ import annotations

from typing import Sequence

import pygame

from combat_engine.loader import ENEMY_TEAM, PLAYER_TEAM
from combat_engine.models import ActionType, Condition, Entity, Stats
from ui_pygame.renderer import COLOR_ACCENT, COLOR_MUTED, COLOR_PANEL, COLOR_TEXT, LOG_X


CONDITION_BLURBS: dict[Condition, str] = {
    Condition.POISONED: "Помеха на атаки",
    Condition.PRONE: "Помеха своим атакам; ближние по вам — с преимуществом",
    Condition.STUNNED: "Пропуск хода",
    Condition.INCAPACITATED: "Не может действовать",
    Condition.UNCONSCIOUS: "0 HP; атаки по вам — с преимуществом",
    Condition.DODGING: "Атаки по вам — с помехой",
}


class UnitInspector:
    """Floating / side card for the inspected combatant."""

    def __init__(self) -> None:
        self.entity: Entity | None = None
        self._font = pygame.font.SysFont("consolas", 16)
        self._small = pygame.font.SysFont("consolas", 13)
        self._title = pygame.font.SysFont("consolas", 18, bold=True)

    @property
    def open(self) -> bool:
        return self.entity is not None

    def clear(self) -> None:
        self.entity = None

    def toggle(self, ent: Entity | None) -> None:
        if ent is None:
            self.clear()
            return
        if self.entity is not None and self.entity.id == ent.id:
            self.clear()
        else:
            self.entity = ent

    def set_entity(self, ent: Entity | None) -> None:
        self.entity = ent

    def draw(self, surface: pygame.Surface) -> None:
        ent = self.entity
        if ent is None:
            return
        # Prefer left of log panel so it stays readable
        w, h = 300, min(520, surface.get_height() - 100)
        x = max(12, LOG_X - w - 16)
        y = 80
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        panel.fill((10, 12, 18, 240))
        surface.blit(panel, (x, y))
        pygame.draw.rect(surface, COLOR_ACCENT, (x, y, w, h), 1)

        cy = y + 12
        team = "Игрок" if ent.team == PLAYER_TEAM else ("Враг" if ent.team == ENEMY_TEAM else ent.team)
        # Procedural portrait
        from game.gfx.character_sprites import get_sprite_for_visual
        from game.gameplay.characters_catalog import resolve_visual_id

        raw_vid = getattr(ent, "visual_id", "") or ""
        if raw_vid.startswith("pc:"):
            vid = raw_vid
        else:
            vid = resolve_visual_id(entity_name=ent.name, visual_id=raw_vid) or raw_vid
        spr = get_sprite_for_visual(vid, scale=2, fallback_team_player=(ent.team == PLAYER_TEAM))
        if spr is not None:
            portrait = spr.portrait()
            big = pygame.transform.scale(portrait, (64, 64))
            surface.blit(big, (x + 12, cy))
            surface.blit(self._title.render(ent.name, True, COLOR_ACCENT), (x + 88, cy))
            cy += 28
            surface.blit(self._small.render(f"Команда: {team}", True, COLOR_MUTED), (x + 88, cy))
            cy += 18
            if ent.visual_id:
                surface.blit(
                    self._small.render(f"Вид: {ent.visual_id}", True, COLOR_MUTED),
                    (x + 88, cy),
                )
                cy += 18
            cy = max(cy, y + 12 + 72)
        else:
            surface.blit(self._title.render(ent.name, True, COLOR_ACCENT), (x + 12, cy))
            cy += 26
            surface.blit(self._small.render(f"Команда: {team}", True, COLOR_MUTED), (x + 12, cy))
            cy += 18
            if ent.visual_id:
                surface.blit(
                    self._small.render(f"Вид: {ent.visual_id}", True, COLOR_MUTED),
                    (x + 12, cy),
                )
                cy += 18

        hp = f"HP {ent.hp}/{ent.max_hp}   AC {ent.ac}   Speed {ent.speed} кл."
        surface.blit(self._font.render(hp, True, COLOR_TEXT), (x + 12, cy))
        cy += 22
        react = "доступна" if ent.reaction_available else "потрачена"
        surface.blit(
            self._small.render(f"Реакция: {react}", True, COLOR_TEXT),
            (x + 12, cy),
        )
        cy += 20
        if ent.is_disengaged:
            surface.blit(self._small.render("Отход активен", True, (140, 200, 160)), (x + 12, cy))
            cy += 18

        cy = self._draw_stats(surface, ent.stats, x + 12, cy, w - 24)
        cy += 8
        surface.blit(self._font.render("Состояния", True, COLOR_ACCENT), (x + 12, cy))
        cy += 20
        conds = list({c.condition for c in ent.conditions})
        if not conds:
            surface.blit(self._small.render("— нет —", True, COLOR_MUTED), (x + 12, cy))
            cy += 18
        else:
            for cond in conds:
                blurb = CONDITION_BLURBS.get(cond, cond.value)
                line = f"• {cond.value}: {blurb}"
                for wrapped in _wrap(self._small, line, w - 28):
                    if cy > y + h - 80:
                        break
                    surface.blit(self._small.render(wrapped, True, COLOR_TEXT), (x + 12, cy))
                    cy += 16

        cy += 6
        surface.blit(self._font.render("Способности", True, COLOR_ACCENT), (x + 12, cy))
        cy += 20
        for action in ent.actions[:10]:
            if cy > y + h - 36:
                surface.blit(self._small.render("…", True, COLOR_MUTED), (x + 12, cy))
                break
            tag = "[B]" if action.action_type is ActionType.BONUS_ACTION else ""
            if action.is_attack:
                info = f"{action.name}{tag} · {action.range_cells}кл · {action.damage_formula}"
            elif action.is_aoe:
                info = f"{action.name}{tag} · AOE r{action.aoe_radius} · {action.damage_formula}"
            else:
                info = f"{action.name}{tag}"
            for wrapped in _wrap(self._small, info, w - 28):
                surface.blit(self._small.render(wrapped, True, COLOR_TEXT), (x + 12, cy))
                cy += 15
            blurb = (action.description or "").strip()
            if blurb:
                for wrapped in _wrap(self._small, blurb, w - 28):
                    if cy > y + h - 40:
                        break
                    surface.blit(self._small.render(wrapped, True, COLOR_MUTED), (x + 12, cy))
                    cy += 14
                cy += 4
        surface.blit(
            self._small.render("ПКМ / Esc — закрыть", True, COLOR_MUTED),
            (x + 12, y + h - 22),
        )

    def _draw_stats(
        self, surface: pygame.Surface, stats: Stats, x: int, y: int, max_w: int
    ) -> int:
        surface.blit(self._font.render("Характеристики", True, COLOR_ACCENT), (x, y))
        y += 20
        rows = (
            ("STR", stats.strength, stats.str_mod),
            ("DEX", stats.dexterity, stats.dex_mod),
            ("CON", stats.constitution, stats.con_mod),
            ("INT", stats.intelligence, stats.int_mod),
            ("WIS", stats.wisdom, stats.wis_mod),
            ("CHA", stats.charisma, stats.cha_mod),
        )
        col_w = max_w // 3
        for i, (name, score, mod) in enumerate(rows):
            cx = x + (i % 3) * col_w
            cy = y + (i // 3) * 34
            surface.blit(self._small.render(name, True, COLOR_MUTED), (cx, cy))
            surface.blit(
                self._font.render(f"{score} ({mod:+d})", True, COLOR_TEXT),
                (cx, cy + 14),
            )
        return y + 76


def _wrap(font: pygame.font.Font, text: str, max_w: int) -> list[str]:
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
    return lines or [text]
