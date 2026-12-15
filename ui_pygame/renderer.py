"""Pygame drawing for tactical combat (no combat_engine side-effects)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Sequence

import pygame

from combat_engine.engine import CombatEngine
from combat_engine.grid import BattleGrid, Pos
from combat_engine.hit_chance import HitEstimate
from combat_engine.loader import ENEMY_TEAM, PLAYER_TEAM
from combat_engine.models import Action, ActionType, Condition, Entity
from ui_pygame.action_help import format_action_help
from ui_pygame.initiative_bar import InitiativeBar, draw_tooltip

if TYPE_CHECKING:
    from ui_pygame.vfx import VFXManager


# Layout ~1280×720 — initiative strip on top; 10×10 grid must clear HUD_Y
WINDOW_W = 1280
WINDOW_H = 720
CELL = 52
GRID_ORIGIN = (36, 80)
LOG_X = 980
LOG_W = 280
LOG_Y = 80
HUD_Y = 600
HUD_H = 110

CONDITION_BADGES: dict[Condition, tuple[str, tuple[int, int, int]]] = {
    Condition.POISONED: ("P", (80, 180, 70)),
    Condition.PRONE: ("↓", (180, 140, 70)),
    Condition.STUNNED: ("S", (160, 90, 200)),
    Condition.INCAPACITATED: ("X", (140, 140, 150)),
    Condition.UNCONSCIOUS: ("KO", (255, 190, 70)),
    Condition.DODGING: ("DODGE", (90, 170, 220)),
}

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


def _wrap_text(text: str, width: int) -> list[str]:
    """Wrap by character budget (monospace HUD)."""
    text = (text or "").strip()
    if not text:
        return []
    lines: list[str] = []
    while text:
        if len(text) <= width:
            lines.append(text)
            break
        cut = text.rfind(" ", 0, width + 1)
        if cut <= 0:
            cut = width
        lines.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    return lines


class CombatRenderer:
    def __init__(self) -> None:
        pygame.font.init()
        self.font = pygame.font.SysFont("consolas", 16)
        self.font_sm = pygame.font.SysFont("consolas", 13)
        self.font_lg = pygame.font.SysFont("consolas", 28)
        self.font_title = pygame.font.SysFont("consolas", 22)
        self.font_badge = pygame.font.SysFont("consolas", 10, bold=True)
        self.initiative_bar = InitiativeBar()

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
        flee_rect: pygame.Rect | None = None,
        vfx: VFXManager | None = None,
        aoe_preview: set[Pos] | None = None,
        hover_entity_id: str | None = None,
        mouse_pos: tuple[int, int] | None = None,
        hit_estimate: HitEstimate | None = None,
        cursor_pos: tuple[int, int] | None = None,
        audio_muted: bool = False,
        show_flee: bool = False,
        help_action: Action | None = None,
        briefing_title: str = "",
        briefing_lines: Sequence[str] | None = None,
    ) -> None:
        surface.fill(COLOR_BG)
        shake = vfx.shake_offset() if vfx is not None else (0, 0)
        self.initiative_bar.draw(surface, engine, hover_entity_id=hover_entity_id)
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
            aoe_preview=aoe_preview or set(),
            highlight_entity_id=hover_entity_id,
        )
        if vfx is not None:
            vfx.draw(surface, shake=shake)
        self._draw_log(surface, log_lines, help_action=help_action)
        self._draw_hud(
            surface,
            engine,
            selected_action_index,
            end_turn_rect,
            action_rects,
            flee_rect=flee_rect,
            audio_muted=audio_muted,
            show_flee=show_flee,
            help_action=help_action,
        )
        if briefing_lines:
            self._draw_briefing(surface, briefing_title, briefing_lines)
        if hover_entity_id and mouse_pos is not None:
            ent = next((e for e in entities if e.id == hover_entity_id), None)
            if ent is not None:
                draw_tooltip(
                    surface,
                    ent,
                    font=self.font_sm,
                    anchor=(mouse_pos[0] + 14, mouse_pos[1] + 18),
                )
        if hit_estimate is not None and cursor_pos is not None:
            self._draw_hit_badge(surface, hit_estimate, cursor_pos)
        if engine.is_finished:
            self._draw_end_banner(surface, engine, new_party_rect)

    def _draw_hit_badge(
        self,
        surface: pygame.Surface,
        estimate: HitEstimate,
        cursor: tuple[int, int],
    ) -> None:
        text = estimate.label
        chip = self.font_sm.render(text, True, (12, 12, 16))
        pad_x, pad_y = 8, 4
        box = pygame.Rect(
            cursor[0] + 16,
            cursor[1] - 28,
            chip.get_width() + pad_x * 2,
            chip.get_height() + pad_y * 2,
        )
        # Keep on screen
        box.x = max(8, min(box.x, surface.get_width() - box.w - 8))
        box.y = max(8, min(box.y, surface.get_height() - box.h - 8))
        color = (220, 200, 120)
        if estimate.kind == "heal":
            color = (120, 200, 150)
        elif estimate.kind == "save":
            color = (160, 180, 220)
        elif estimate.mode == "disadvantage":
            color = (200, 140, 100)
        elif estimate.mode == "advantage":
            color = (140, 210, 140)
        pygame.draw.rect(surface, color, box, border_radius=4)
        pygame.draw.rect(surface, (40, 40, 48), box, 1, border_radius=4)
        surface.blit(chip, (box.x + pad_x, box.y + pad_y))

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
        aoe_preview: set[Pos] | None = None,
        highlight_entity_id: str | None = None,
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

        aoe_cells = aoe_preview or set()
        if aoe_cells:
            aoe_surf = pygame.Surface((CELL - 2, CELL - 2), pygame.SRCALPHA)
            aoe_surf.fill((255, 120, 40, 70))
            for pos in aoe_cells:
                r = self.cell_rect(pos, shake=shake).inflate(-2, -2)
                surface.blit(aoe_surf, r.topleft)
                pygame.draw.rect(surface, (255, 140, 50), r, 2)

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

        from game.gfx.character_sprites import blit_character, get_sprite_for_visual
        from game.gameplay.characters_catalog import resolve_visual_id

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
            feet = (center[0], center[1] + radius - 2)
            raw_vid = getattr(ent, "visual_id", "") or ""
            # Keep pc:race:class tokens; otherwise map to cast id when possible.
            if raw_vid.startswith("pc:"):
                vid = raw_vid
            else:
                vid = resolve_visual_id(entity_name=ent.name, visual_id=raw_vid) or raw_vid
            pose = None
            facing = True
            moving = False
            phase = 0.0
            if vfx is not None:
                # Walk frames while path-tweening
                if any(m.entity_id == ent.id and not m.done for m in vfx.movements):
                    moving = True
                    phase = (pygame.time.get_ticks() % 500) / 500.0
                hit = vfx._poses().get(ent.id)
                if hit is not None:
                    pose, facing = hit
                    phase = 0.35 if pose == "attack" else 0.5
            drawn = False
            if vid:
                drawn = blit_character(
                    surface,
                    vid,
                    feet,
                    scale=2,
                    facing_right=facing,
                    anchor="midbottom",
                    moving=moving,
                    phase=phase,
                    pose=pose,
                )
            if not drawn:
                spr = get_sprite_for_visual(
                    vid,
                    scale=2,
                    fallback_team_player=(ent.team == PLAYER_TEAM),
                )
                if spr is not None:
                    frame = spr.frame(
                        facing_right=facing,
                        moving=moving,
                        phase=phase,
                        pose=pose,
                    )
                    surface.blit(frame, frame.get_rect(midbottom=feet))
                    drawn = True
            if not drawn:
                pygame.draw.circle(surface, color, center, radius)
                letter = self.font_title.render(ent.name[:1].upper(), True, COLOR_TEXT)
                surface.blit(letter, letter.get_rect(center=(center[0], center[1] - 4)))

            bar = pygame.Rect(center[0] - radius + 2, center[1] + radius - 6, radius * 2 - 4, 6)
            pygame.draw.rect(surface, COLOR_HP_BG, bar)
            ratio = max(0.0, min(1.0, (ent.hp or 0) / max(1, ent.max_hp)))
            fill = pygame.Rect(bar.x, bar.y, int(bar.width * ratio), bar.height)
            pygame.draw.rect(surface, COLOR_HP, fill)
            self._draw_condition_badges(surface, ent, bar)

            # Unconscious / death-save overlay
            if ent.has_condition(Condition.UNCONSCIOUS) and not ent.is_permanently_dead:
                shade = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
                shade.fill((10, 10, 14, 120))
                surface.blit(shade, (center[0] - radius, center[1] - radius))
                ko = self.font_sm.render("KO", True, (255, 200, 80))
                surface.blit(ko, ko.get_rect(center=(center[0], center[1] - 6)))
                # Death save pips: green successes / red failures
                pip_y = center[1] + radius + 4
                for i in range(3):
                    px = center[0] - 14 + i * 10
                    col = (60, 180, 90) if i < ent.death_save_successes else (40, 50, 45)
                    pygame.draw.circle(surface, col, (px, pip_y), 3)
                for i in range(3):
                    px = center[0] - 14 + i * 10
                    col = (200, 60, 60) if i < ent.death_save_failures else (50, 35, 35)
                    pygame.draw.circle(surface, col, (px, pip_y + 8), 3)
                if ent.is_stabilized:
                    stab = self.font_sm.render("STAB", True, (140, 200, 255))
                    surface.blit(stab, stab.get_rect(midtop=(center[0], pip_y + 12)))

            if actor is not None and ent.id == actor.id:
                frame = pygame.Rect(center[0] - radius - 4, center[1] - radius - 4, (radius + 4) * 2, (radius + 4) * 2)
                pygame.draw.rect(surface, COLOR_ACTIVE, frame, 3)

            # Hover sync from initiative strip
            if highlight_entity_id and ent.id == highlight_entity_id:
                pulse = 3 + int((pygame.time.get_ticks() // 180) % 3)
                pygame.draw.circle(
                    surface, (140, 220, 255), center, radius + 6 + pulse, 2
                )
                pygame.draw.circle(
                    surface, (230, 245, 255), center, radius + 2, 1
                )

    def _draw_condition_badges(
        self, surface: pygame.Surface, ent: Entity, hp_bar: pygame.Rect
    ) -> None:
        """Compact coloured markers for active conditions near the unit HP bar."""
        seen: set[Condition] = set()
        x = hp_bar.right + 2
        y = hp_bar.y - 2
        for timed in ent.conditions:
            cond = timed.condition
            if cond in seen:
                continue
            seen.add(cond)
            meta = CONDITION_BADGES.get(cond)
            if meta is None:
                continue
            label, color = meta
            # UNCONSCIOUS already has a large KO overlay; keep a tiny badge too
            chip = self.font_badge.render(label, True, (12, 12, 16))
            pad_x, pad_y = 3, 1
            box = pygame.Rect(x, y, chip.get_width() + pad_x * 2, chip.get_height() + pad_y * 2)
            pygame.draw.rect(surface, color, box, border_radius=2)
            surface.blit(chip, (box.x + pad_x, box.y + pad_y))
            x = box.right + 2

    def _draw_log(
        self,
        surface: pygame.Surface,
        log_lines: Sequence[str],
        *,
        help_action: Action | None = None,
    ) -> None:
        panel = pygame.Rect(LOG_X, LOG_Y, LOG_W, HUD_Y - LOG_Y - 10)
        pygame.draw.rect(surface, COLOR_PANEL, panel)
        pygame.draw.rect(surface, COLOR_ACCENT, panel, 1)
        title = self.font_title.render("Лог боя", True, COLOR_ACCENT)
        surface.blit(title, (LOG_X + 12, LOG_Y + 8))
        y = LOG_Y + 36

        if help_action is not None:
            name, meta, desc = format_action_help(help_action)
            surface.blit(self.font_sm.render("Умение", True, COLOR_ACCENT), (LOG_X + 10, y))
            y += 18
            surface.blit(
                self.font_sm.render(name[:34], True, COLOR_ACTIVE),
                (LOG_X + 10, y),
            )
            y += 17
            for chunk in _wrap_text(meta, 34):
                surface.blit(self.font_sm.render(chunk, True, COLOR_MUTED), (LOG_X + 10, y))
                y += 15
            for chunk in _wrap_text(desc, 34):
                surface.blit(self.font_sm.render(chunk, True, COLOR_TEXT), (LOG_X + 10, y))
                y += 15
            y += 6
            pygame.draw.line(
                surface,
                (60, 58, 70),
                (LOG_X + 10, y),
                (LOG_X + LOG_W - 12, y),
                1,
            )
            y += 8

        max_lines = max(4, (panel.bottom - y - 8) // 18)
        for line in list(log_lines)[-max_lines:]:
            text = line if len(line) < 36 else line[:33] + "…"
            surface.blit(self.font_sm.render(text, True, COLOR_TEXT), (LOG_X + 10, y))
            y += 18
            if y > panel.bottom - 16:
                break

    def _draw_briefing(
        self,
        surface: pygame.Surface,
        title: str,
        lines: Sequence[str],
    ) -> None:
        overlay = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        surface.blit(overlay, (0, 0))
        box_w, box_h = 640, 56 + 22 * max(1, len(lines)) + 36
        box = pygame.Rect(WINDOW_W // 2 - box_w // 2, WINDOW_H // 2 - box_h // 2 - 40, box_w, box_h)
        pygame.draw.rect(surface, COLOR_PANEL, box, border_radius=6)
        pygame.draw.rect(surface, COLOR_ACCENT, box, 2, border_radius=6)
        surface.blit(
            self.font_title.render(title or "Столкновение", True, COLOR_ACTIVE),
            (box.x + 20, box.y + 16),
        )
        yy = box.y + 48
        for line in lines:
            surface.blit(self.font.render(line[:70], True, COLOR_TEXT), (box.x + 20, yy))
            yy += 22
        tip = self.font_sm.render("Space / ЛКМ / Enter — продолжить бой", True, COLOR_MUTED)
        surface.blit(tip, tip.get_rect(midbottom=(box.centerx, box.bottom - 12)))

    def _draw_hud(
        self,
        surface: pygame.Surface,
        engine: CombatEngine,
        selected_action_index: int,
        end_turn_rect: pygame.Rect,
        action_rects: list[pygame.Rect],
        *,
        flee_rect: pygame.Rect | None = None,
        audio_muted: bool = False,
        show_flee: bool = False,
        help_action: Action | None = None,
    ) -> None:
        panel = pygame.Rect(20, HUD_Y, LOG_X - 40, HUD_H)
        pygame.draw.rect(surface, COLOR_PANEL, panel)
        pygame.draw.rect(surface, (60, 58, 70), panel, 1)

        actor = engine.current_actor
        if actor is None:
            surface.blit(self.font.render("Нет активного юнита", True, COLOR_MUTED), (36, HUD_Y + 20))
            return

        # Right strip: End Turn (+ Flee in story mode). Action chips stay left of it.
        end_w, end_h = 148, 36
        end_gap = 12
        end_turn_rect.update(
            panel.right - end_gap - end_w,
            HUD_Y + 40,
            end_w,
            end_h,
        )
        if show_flee and flee_rect is not None and not engine.is_finished:
            flee_w = 118
            flee_rect.update(
                end_turn_rect.x - 8 - flee_w,
                end_turn_rect.y,
                flee_w,
                end_h,
            )
            actions_right = flee_rect.left - 10
        else:
            if flee_rect is not None:
                flee_rect.update(0, 0, 0, 0)
            actions_right = end_turn_rect.left - 10
        actions_left = panel.left + 16

        team_tag = "Игрок" if actor.team == PLAYER_TEAM else "ИИ"
        act_mark = "да" if actor.resources.action else "нет"
        bonus_mark = "да" if actor.resources.bonus_action else "нет"
        header = (
            f"{actor.name} [{team_tag}]  HP {actor.hp}/{actor.max_hp}  AC {actor.ac}  "
            f"Move {actor.resources.movement}/{actor.speed}  "
            f"Действ:{act_mark}  Бонус:{bonus_mark}"
        )
        surface.blit(self.font.render(header, True, COLOR_TEXT), (actions_left, HUD_Y + 8))

        action_rects.clear()
        x = actions_left
        y = HUD_Y + 34
        btn_h = 24
        for i, action in enumerate(actor.actions):
            ready = actor.cooldown_ready(action) and actor.resources.can_spend(action.action_type)
            hotkey = ""
            if action.has_tag("dash"):
                hotkey = "Q"
            elif action.has_tag("disengage"):
                hotkey = "E"
            elif action.has_tag("dodge"):
                hotkey = "X"
            prefix = f"{hotkey}." if hotkey else f"{i + 1}."
            label = f"{prefix} {action.name}"
            if action.range_cells > 0 and action.is_attack:
                label += f" ({action.range_cells}кл)"
            if action.action_type is ActionType.BONUS_ACTION:
                label += " [B]"
            text_w = self.font_sm.size(label)[0] + 14
            w = max(88, min(160, text_w))
            if x > actions_left and x + w > actions_right:
                x = actions_left
                y += btn_h + 4
            if x + w > actions_right:
                w = max(72, actions_right - x)
            if self.font_sm.size(label)[0] > w - 12:
                while len(label) > 3 and self.font_sm.size(label + "...")[0] > w - 12:
                    label = label[:-1]
                label = label.rstrip() + "..."
            rect = pygame.Rect(x, y, w, btn_h)
            action_rects.append(rect)
            hot = i == selected_action_index
            color = COLOR_BTN_HOT if hot else COLOR_BTN
            if action.has_tag("dash") or action.has_tag("disengage") or action.has_tag("dodge"):
                color = (45, 70, 90) if ready else (35, 34, 40)
            elif not ready:
                color = (35, 34, 40)
            pygame.draw.rect(surface, color, rect, border_radius=4)
            border = COLOR_ACTIVE if hot else (
                (90, 140, 170) if hotkey else (80, 78, 90)
            )
            pygame.draw.rect(surface, border, rect, 1, border_radius=4)
            surface.blit(
                self.font_sm.render(label, True, COLOR_TEXT if ready else COLOR_MUTED),
                (rect.x + 6, rect.y + 4),
            )
            x += w + 6

        if show_flee and flee_rect is not None and flee_rect.width > 0:
            pygame.draw.rect(surface, (55, 40, 48), flee_rect, border_radius=4)
            pygame.draw.rect(surface, (160, 90, 90), flee_rect, 1, border_radius=4)
            flee_label = self.font_sm.render("Бежать (Esc)", True, COLOR_TEXT)
            surface.blit(flee_label, flee_label.get_rect(center=flee_rect.center))

        pygame.draw.rect(surface, COLOR_BTN_HOT, end_turn_rect, border_radius=4)
        pygame.draw.rect(surface, COLOR_ACTIVE, end_turn_rect, 1, border_radius=4)
        end_label = self.font.render("Ход (Space)", True, COLOR_TEXT)
        surface.blit(end_label, end_label.get_rect(center=end_turn_rect.center))

        flags = []
        if actor.is_disengaged:
            flags.append("Отход")
        if actor.has_condition(Condition.DODGING):
            flags.append("Уклон")
        if not actor.reaction_available:
            flags.append("реакция x")
        if audio_muted:
            flags.append("без звука")
        flag_s = (" · " + ", ".join(flags)) if flags else ""
        flee_hint = " · Esc бежать" if show_flee and not engine.is_finished else ""
        if help_action is not None:
            _, meta, _ = format_action_help(help_action)
            tip = f"{help_action.name}: {meta}"
            if len(tip) > 78:
                tip = tip[:75] + "..."
            hint = self.font_sm.render(tip, True, COLOR_TEXT)
        else:
            hint = self.font_sm.render(
                f"ЛКМ ход · ПКМ осмотр · % · Q/E/X · V · Space{flee_hint}{flag_s}",
                True,
                COLOR_MUTED,
            )
        surface.blit(hint, (actions_left, panel.bottom - 18))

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
