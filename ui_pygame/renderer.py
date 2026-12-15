"""Pygame drawing for tactical combat (no combat_engine side-effects)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Sequence

import pygame

from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid, Pos
from combat_engine.loader import ENEMY_TEAM, PLAYER_TEAM
from combat_engine.models import ActionType, Entity

if TYPE_CHECKING:
    from ui_pygame.vfx import VFXManager


# Layout ~1280×720
WINDOW_W = 1280
WINDOW_H = 720
CELL = 56
GRID_ORIGIN = (36, 28)
LOG_X = 980
LOG_W = 280
HUD_Y = 600
HUD_H = 110

COLOR_BG = (18, 16, 22)
COLOR_GRID = (42, 40, 48)
COLOR_GRID_LINE = (70, 68, 78)
COLOR_WALL = (55, 55, 62)
COLOR_REACH = (40, 140, 70, 90)
COLOR_AIM = (180, 40, 40, 110)
COLOR_PATH = (220, 200, 80)
COLOR_ACTIVE = (240, 210, 60)
COLOR_HERO = (70, 130, 220)
COLOR_ENEMY = (190, 55, 55)
COLOR_TEXT = (230, 224, 210)
COLOR_MUTED = (140, 138, 150)
COLOR_PANEL = (12, 12, 16)
COLOR_HP = (60, 180, 90)
COLOR_HP_BG = (40, 30, 30)
COLOR_BTN = (50, 48, 62)
COLOR_BTN_HOT = (90, 70, 40)
COLOR_ACCENT = (160, 40, 48)


class CombatRenderer:
    def __init__(self) -> None:
        pygame.font.init()
        self.font = pygame.font.SysFont("consolas", 16)
        self.font_sm = pygame.font.SysFont("consolas", 13)
        self.font_lg = pygame.font.SysFont("consolas", 28)
        self.font_title = pygame.font.SysFont("consolas", 22)

    def cell_rect(self, pos: Pos, *, shake: tuple[int, int] = (0, 0)) -> pygame.Rect:
        x, y = pos
        return pygame.Rect(
            GRID_ORIGIN[0] + x * CELL + shake[0],
            GRID_ORIGIN[1] + y * CELL + shake[1],
            CELL,
            CELL,
        )

    def pos_at_pixel(self, mx: int, my: int, grid: BattleGrid) -> Pos | None:
        gx = (mx - GRID_ORIGIN[0]) // CELL
        gy = (my - GRID_ORIGIN[1]) // CELL
        if 0 <= gx < grid.width and 0 <= gy < grid.height:
            return (int(gx), int(gy))
        return None

    def draw(
        self,
        surface: pygame.Surface,
        *,
        engine: CombatEngine,
        grid: BattleGrid,
        entities: Sequence[Entity],
        log_lines: Sequence[str],
        selected_action_index: int,
        hover: Pos | None,
        reachable: set[Pos],
        path_preview: list[Pos],
        aim_enemy: Entity | None,
        end_turn_rect: pygame.Rect,
        action_rects: list[pygame.Rect],
        new_party_rect: pygame.Rect | None = None,
        vfx: VFXManager | None = None,
    ) -> None:
        surface.fill(COLOR_BG)
        shake = vfx.shake_offset() if vfx is not None else (0, 0)
        self._draw_grid(
            surface,
            grid,
            engine,
            entities,
            reachable,
            path_preview,
            hover,
            aim_enemy,
            shake=shake,
            vfx=vfx,
        )
        if vfx is not None:
            vfx.draw(surface, shake=shake)
        self._draw_log(surface, log_lines)
        self._draw_hud(
            surface,
            engine,
            selected_action_index,
            end_turn_rect,
            action_rects,
        )
        if engine.is_finished:
            self._draw_end_banner(surface, engine, new_party_rect)

    def _draw_grid(
        self,
        surface: pygame.Surface,
        grid: BattleGrid,
        engine: CombatEngine,
        entities: Sequence[Entity],
        reachable: set[Pos],
        path_preview: list[Pos],
        hover: Pos | None,
        aim_enemy: Entity | None,
        *,
        shake: tuple[int, int],
        vfx: VFXManager | None,
    ) -> None:
        ox, oy = shake
        board = pygame.Rect(
            GRID_ORIGIN[0] + ox,
            GRID_ORIGIN[1] + oy,
            grid.width * CELL,
            grid.height * CELL,
        )
        pygame.draw.rect(surface, COLOR_GRID, board)

        for y in range(grid.height):
            for x in range(grid.width):
                pos = (x, y)
                rect = self.cell_rect(pos, shake=shake)
                if pos in grid.obstacles:
                    pygame.draw.rect(surface, COLOR_WALL, rect.inflate(-2, -2))
                else:
                    pygame.draw.rect(surface, COLOR_GRID_LINE, rect, 1)

        reach_surf = pygame.Surface((CELL - 4, CELL - 4), pygame.SRCALPHA)
        reach_surf.fill(COLOR_REACH)
        for pos in reachable:
            r = self.cell_rect(pos, shake=shake).inflate(-4, -4)
            surface.blit(reach_surf, r.topleft)

        for i, pos in enumerate(path_preview):
            if i == 0:
                continue
            c = self.cell_rect(pos, shake=shake).center
            pygame.draw.circle(surface, COLOR_PATH, c, 5)

        if aim_enemy is not None and aim_enemy.is_alive:
            aim = pygame.Surface((CELL - 4, CELL - 4), pygame.SRCALPHA)
            aim.fill(COLOR_AIM)
            r = self.cell_rect(aim_enemy.position, shake=shake).inflate(-4, -4)
            surface.blit(aim, r.topleft)

        if hover is not None and hover not in grid.obstacles:
            pygame.draw.rect(surface, (200, 200, 220), self.cell_rect(hover, shake=shake), 2)

        actor = engine.current_actor
        for ent in entities:
            if not ent.is_alive:
                continue
            if vfx is not None:
                cx, cy = vfx.get_visual(ent.id, ent.position)
                center = (int(cx) + ox, int(cy) + oy)
            else:
                center = self.cell_rect(ent.position, shake=shake).center

            color = COLOR_HERO if ent.team == PLAYER_TEAM else COLOR_ENEMY
            radius = CELL // 2 - 8
            pygame.draw.circle(surface, color, center, radius)
            letter = self.font_title.render(ent.name[:1].upper(), True, COLOR_TEXT)
            surface.blit(letter, letter.get_rect(center=(center[0], center[1] - 4)))

            bar = pygame.Rect(center[0] - radius + 2, center[1] + radius - 6, radius * 2 - 4, 6)
            pygame.draw.rect(surface, COLOR_HP_BG, bar)
            ratio = max(0.0, min(1.0, (ent.hp or 0) / max(1, ent.max_hp)))
            fill = pygame.Rect(bar.x, bar.y, int(bar.width * ratio), bar.height)
            pygame.draw.rect(surface, COLOR_HP, fill)

            if actor is not None and ent.id == actor.id:
                frame = pygame.Rect(center[0] - radius - 4, center[1] - radius - 4, (radius + 4) * 2, (radius + 4) * 2)
                pygame.draw.rect(surface, COLOR_ACTIVE, frame, 3)

    def _draw_log(self, surface: pygame.Surface, log_lines: Sequence[str]) -> None:
        panel = pygame.Rect(LOG_X, 20, LOG_W, HUD_Y - 30)
        pygame.draw.rect(surface, COLOR_PANEL, panel)
        pygame.draw.rect(surface, COLOR_ACCENT, panel, 1)
        title = self.font_title.render("Лог боя", True, COLOR_ACCENT)
        surface.blit(title, (LOG_X + 12, 28))
        y = 60
        for line in list(log_lines)[-18:]:
            text = line if len(line) < 36 else line[:33] + "…"
            surface.blit(self.font_sm.render(text, True, COLOR_TEXT), (LOG_X + 10, y))
            y += 18

    def _draw_hud(
        self,
        surface: pygame.Surface,
        engine: CombatEngine,
        selected_action_index: int,
        end_turn_rect: pygame.Rect,
        action_rects: list[pygame.Rect],
    ) -> None:
        panel = pygame.Rect(20, HUD_Y, LOG_X - 40, HUD_H)
        pygame.draw.rect(surface, COLOR_PANEL, panel)
        pygame.draw.rect(surface, (60, 58, 70), panel, 1)

        actor = engine.current_actor
        if actor is None:
            surface.blit(self.font.render("Нет активного юнита", True, COLOR_MUTED), (36, HUD_Y + 20))
            return

        team_tag = "Игрок" if actor.team == PLAYER_TEAM else "ИИ"
        header = (
            f"{actor.name} [{team_tag}]  HP {actor.hp}/{actor.max_hp}  AC {actor.ac}  "
            f"Move {actor.resources.movement}/{actor.speed}  "
            f"Action={'✓' if actor.resources.action else '✗'}  "
            f"Bonus={'✓' if actor.resources.bonus_action else '✗'}"
        )
        surface.blit(self.font.render(header, True, COLOR_TEXT), (36, HUD_Y + 12))

        action_rects.clear()
        x = 36
        y = HUD_Y + 48
        for i, action in enumerate(actor.actions):
            ready = actor.cooldown_ready(action) and actor.resources.can_spend(action.action_type)
            label = f"{i + 1}. {action.name} ({action.range_cells}кл)"
            if action.action_type is ActionType.BONUS_ACTION:
                label += " [B]"
            w = max(140, self.font_sm.size(label)[0] + 16)
            rect = pygame.Rect(x, y, w, 28)
            action_rects.append(rect)
            hot = i == selected_action_index
            color = COLOR_BTN_HOT if hot else COLOR_BTN
            if not ready:
                color = (35, 34, 40)
            pygame.draw.rect(surface, color, rect, border_radius=4)
            pygame.draw.rect(surface, COLOR_ACTIVE if hot else (80, 78, 90), rect, 1, border_radius=4)
            surface.blit(
                self.font_sm.render(label, True, COLOR_TEXT if ready else COLOR_MUTED),
                (rect.x + 8, rect.y + 6),
            )
            x += w + 8

        end_turn_rect.update(LOG_X - 200, HUD_Y + 48, 160, 36)
        pygame.draw.rect(surface, COLOR_BTN_HOT, end_turn_rect, border_radius=4)
        pygame.draw.rect(surface, COLOR_ACTIVE, end_turn_rect, 1, border_radius=4)
        end_label = self.font.render("Ход (Space)", True, COLOR_TEXT)
        surface.blit(end_label, end_label.get_rect(center=end_turn_rect.center))
        hint = self.font_sm.render(
            "ЛКМ: ходить / атаковать · 1-9: умение · Space: завершить ход · R: рестарт",
            True,
            COLOR_MUTED,
        )
        surface.blit(hint, (36, HUD_Y + 86))

    def _draw_end_banner(
        self,
        surface: pygame.Surface,
        engine: CombatEngine,
        new_party_rect: pygame.Rect | None = None,
    ) -> None:
        overlay = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        surface.blit(overlay, (0, 0))
        winner = engine.winning_team or "—"
        if winner == PLAYER_TEAM:
            msg = "Победа героев!"
        elif winner == ENEMY_TEAM:
            msg = "Поражение…"
        else:
            msg = "Бой окончен"
        cx = WINDOW_W // 2 - 100
        cy = WINDOW_H // 2 - 40
        title = self.font_lg.render(msg, True, COLOR_TEXT)
        sub = self.font.render("R — рестарт этого боя · Esc — выход", True, COLOR_MUTED)
        surface.blit(title, title.get_rect(center=(cx, cy)))
        surface.blit(sub, sub.get_rect(center=(cx, cy + 36)))

        if new_party_rect is not None:
            new_party_rect.update(cx - 90, cy + 70, 200, 40)
            pygame.draw.rect(surface, COLOR_BTN_HOT, new_party_rect, border_radius=6)
            pygame.draw.rect(surface, COLOR_ACTIVE, new_party_rect, 2, border_radius=6)
            label = self.font.render("Новый отряд (M)", True, COLOR_TEXT)
            surface.blit(label, label.get_rect(center=new_party_rect.center))
