"""Visual effects for tactical combat (UI-only; driven by combat events)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Sequence

import pygame

from combat_engine.events import CombatEvent
from combat_engine.grid import Pos
from combat_engine.models import Entity
from ui_pygame.renderer import CELL, GRID_ORIGIN


MOVE_CELLS_PER_SEC = 9.0
FLOAT_DURATION = 1.15
MELEE_FLASH_DURATION = 0.25
PROJECTILE_DURATION = 0.22
HEAL_RING_DURATION = 0.4
AOE_BLAST_DURATION = 0.45
SHAKE_DURATION = 0.15
SHAKE_MAGNITUDE = 4.0


def cell_center(pos: Pos) -> tuple[float, float]:
    x, y = pos
    return (
        GRID_ORIGIN[0] + x * CELL + CELL / 2,
        GRID_ORIGIN[1] + y * CELL + CELL / 2,
    )


def _outline_text(
    font: pygame.font.Font,
    text: str,
    color: tuple[int, int, int],
    outline: tuple[int, int, int] = (12, 10, 14),
) -> pygame.Surface:
    base = font.render(text, True, color)
    ow = font.render(text, True, outline)
    w, h = base.get_size()
    surf = pygame.Surface((w + 4, h + 4), pygame.SRCALPHA)
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        surf.blit(ow, (2 + dx, 2 + dy))
    surf.blit(base, (2, 2))
    return surf


@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    color: tuple[int, int, int]
    duration: float = FLOAT_DURATION
    age: float = 0.0
    delay: float = 0.0
    large: bool = False
    vy: float = -42.0

    @property
    def alive(self) -> bool:
        return self.age < self.duration + self.delay

    def update(self, dt: float) -> None:
        if self.delay > 0:
            self.delay = max(0.0, self.delay - dt)
            return
        self.age += dt
        self.y += self.vy * dt

    def alpha(self) -> int:
        if self.delay > 0:
            return 0
        t = self.age / max(1e-6, self.duration)
        return max(0, min(255, int(255 * (1.0 - t))))


@dataclass
class MovementTween:
    entity_id: str
    points: list[tuple[float, float]]
    speed: float = MOVE_CELLS_PER_SEC * CELL
    segment: int = 0
    t: float = 0.0  # 0..1 along current segment

    @property
    def done(self) -> bool:
        return self.segment >= len(self.points) - 1 and self.t >= 1.0

    def remaining_seconds(self) -> float:
        """Estimated time until this tween finishes (for sequencing attack VFX)."""
        if self.done or len(self.points) < 2 or self.speed <= 0:
            return 0.0
        dist = 0.0
        seg = self.segment
        u = self.t
        while seg < len(self.points) - 1:
            a = self.points[seg]
            b = self.points[seg + 1]
            seg_len = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
            dist += (1.0 - u) * seg_len
            seg += 1
            u = 0.0
        return dist / self.speed

    def position(self) -> tuple[float, float]:
        if not self.points:
            return (0.0, 0.0)
        if len(self.points) == 1 or self.done:
            return self.points[-1]
        a = self.points[self.segment]
        b = self.points[min(self.segment + 1, len(self.points) - 1)]
        u = min(1.0, self.t)
        return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)

    def update(self, dt: float) -> None:
        if self.done or len(self.points) < 2:
            self.t = 1.0
            self.segment = max(0, len(self.points) - 1)
            return
        remaining = self.speed * dt
        while remaining > 0 and self.segment < len(self.points) - 1:
            a = self.points[self.segment]
            b = self.points[self.segment + 1]
            seg_len = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
            dist_left = (1.0 - self.t) * seg_len
            if remaining >= dist_left:
                remaining -= dist_left
                self.segment += 1
                self.t = 0.0
                if self.segment >= len(self.points) - 1:
                    self.t = 1.0
                    break
            else:
                self.t += remaining / seg_len
                remaining = 0.0


@dataclass
class MeleeFlash:
    x: float
    y: float
    duration: float = MELEE_FLASH_DURATION
    age: float = 0.0
    delay: float = 0.0

    @property
    def done(self) -> bool:
        return self.age >= self.duration + self.delay

    def update(self, dt: float) -> None:
        if self.delay > 0:
            self.delay = max(0.0, self.delay - dt)
            return
        self.age += dt


@dataclass
class Projectile:
    x0: float
    y0: float
    x1: float
    y1: float
    duration: float = PROJECTILE_DURATION
    age: float = 0.0
    delay: float = 0.0
    color: tuple[int, int, int] = (240, 210, 120)

    @property
    def done(self) -> bool:
        return self.age >= self.duration + self.delay

    def update(self, dt: float) -> None:
        if self.delay > 0:
            self.delay = max(0.0, self.delay - dt)
            return
        self.age += dt

    def position(self) -> tuple[float, float]:
        u = min(1.0, self.age / max(1e-6, self.duration))
        # ease-out
        u = 1.0 - (1.0 - u) * (1.0 - u)
        return (self.x0 + (self.x1 - self.x0) * u, self.y0 + (self.y1 - self.y0) * u)


@dataclass
class HealRing:
    x: float
    y: float
    duration: float = HEAL_RING_DURATION
    age: float = 0.0

    @property
    def done(self) -> bool:
        return self.age >= self.duration

    def update(self, dt: float) -> None:
        self.age += dt


@dataclass
class AoeBlast:
    x: float
    y: float
    radius_cells: int = 1
    duration: float = AOE_BLAST_DURATION
    age: float = 0.0
    color: tuple[int, int, int] = (255, 120, 40)

    @property
    def done(self) -> bool:
        return self.age >= self.duration

    def update(self, dt: float) -> None:
        self.age += dt


@dataclass
class ScreenShake:
    duration: float = SHAKE_DURATION
    age: float = 0.0
    magnitude: float = SHAKE_MAGNITUDE

    @property
    def done(self) -> bool:
        return self.age >= self.duration

    def update(self, dt: float) -> None:
        self.age += dt

    def offset(self) -> tuple[int, int]:
        if self.done:
            return (0, 0)
        falloff = 1.0 - self.age / self.duration
        m = self.magnitude * falloff
        return (int(random.uniform(-m, m)), int(random.uniform(-m, m)))


@dataclass
class VFXManager:
    """Owns all transient combat visuals and interpolated unit positions."""

    visual_pos: dict[str, tuple[float, float]] = field(default_factory=dict)
    movements: list[MovementTween] = field(default_factory=list)
    floats: list[FloatingText] = field(default_factory=list)
    flashes: list[MeleeFlash] = field(default_factory=list)
    projectiles: list[Projectile] = field(default_factory=list)
    heal_rings: list[HealRing] = field(default_factory=list)
    aoe_blasts: list[AoeBlast] = field(default_factory=list)
    shake: ScreenShake | None = None
    pose_book: object | None = None  # CombatPoseBook (lazy)
    atmosphere: object | None = None  # Atmosphere (lazy, combat mode)
    _fonts_ready: bool = False
    font: pygame.font.Font | None = None
    font_lg: pygame.font.Font | None = None

    def _poses(self):
        if self.pose_book is None:
            from game.gfx.animator import CombatPoseBook

            self.pose_book = CombatPoseBook()
        return self.pose_book

    def _ensure_fonts(self) -> None:
        if self._fonts_ready:
            return
        pygame.font.init()
        self.font = pygame.font.SysFont("consolas", 18, bold=True)
        self.font_lg = pygame.font.SysFont("consolas", 26, bold=True)
        self._fonts_ready = True

    def clear(self) -> None:
        self.visual_pos.clear()
        self.movements.clear()
        self.floats.clear()
        self.flashes.clear()
        self.projectiles.clear()
        self.heal_rings.clear()
        self.aoe_blasts.clear()
        self.shake = None
        if self.pose_book is not None:
            self.pose_book.poses.clear()  # type: ignore[attr-defined]

    def sync_entities(self, entities: Sequence[Entity]) -> None:
        """Snap visuals to logical positions (call after encounter build / restart)."""
        self.clear()
        for ent in entities:
            self.visual_pos[ent.id] = cell_center(ent.position)

    def get_visual(self, entity_id: str, fallback: Pos | None = None) -> tuple[float, float]:
        if entity_id in self.visual_pos:
            return self.visual_pos[entity_id]
        if fallback is not None:
            return cell_center(fallback)
        return (0.0, 0.0)

    @property
    def is_busy(self) -> bool:
        """True while movement or attack/heal impact animations play (blocks AI)."""
        if self.movements:
            return True
        if self.flashes or self.projectiles or self.heal_rings or self.aoe_blasts:
            return True
        return False

    def shake_offset(self) -> tuple[int, int]:
        if self.shake is None or self.shake.done:
            return (0, 0)
        return self.shake.offset()

    def movement_hold_delay(self) -> float:
        """Seconds to wait so attack/damage VFX play after current move tweens."""
        if not self.movements:
            return 0.0
        return max(m.remaining_seconds() for m in self.movements)

    def handle_event(
        self,
        event: CombatEvent,
        *,
        entities: Sequence[Entity],
    ) -> None:
        by_id = {e.id: e for e in entities}
        et = event.type
        p = event.payload

        if et == "EntityMoved":
            eid = str(p.get("entity_id", ""))
            path_raw = p.get("path") or []
            path_cells: list[Pos] = []
            for node in path_raw:
                if isinstance(node, (list, tuple)) and len(node) >= 2:
                    path_cells.append((int(node[0]), int(node[1])))
            if not path_cells:
                to_pos = p.get("to_pos")
                if isinstance(to_pos, (list, tuple)) and len(to_pos) >= 2:
                    path_cells = [(int(to_pos[0]), int(to_pos[1]))]
            if not path_cells:
                return
            points = [cell_center(c) for c in path_cells]
            # Start from current visual if present
            if eid in self.visual_pos and points:
                points[0] = self.visual_pos[eid]
            self.movements = [m for m in self.movements if m.entity_id != eid]
            self.movements.append(MovementTween(entity_id=eid, points=points))
            self.visual_pos[eid] = points[0]
            return

        if et == "OpportunityAttackTriggered":
            attacker = by_id.get(str(p.get("attacker_id", "")))
            target = by_id.get(str(p.get("target_id", "")))
            if target is None:
                return
            tx, ty = self.get_visual(target.id, target.position)
            if attacker is not None:
                ax, ay = self.get_visual(attacker.id, attacker.position)
                self.flashes.append(MeleeFlash(x=tx, y=ty))
                # Brief lunge cue from attacker toward target
                mid_x = (ax + tx) / 2
                mid_y = (ay + ty) / 2
                self.flashes.append(MeleeFlash(x=mid_x, y=mid_y))
            else:
                self.flashes.append(MeleeFlash(x=tx, y=ty))
            self.floats.append(
                FloatingText(
                    x=tx,
                    y=ty - 18,
                    text="OA!",
                    color=(255, 170, 70),
                    large=True,
                    vy=-55.0,
                )
            )
            return

        if et == "AttackRolled":
            attacker = by_id.get(str(p.get("attacker_id", "")))
            target = by_id.get(str(p.get("target_id", "")))
            if attacker is None or target is None:
                return
            # Wait for mover to finish walking before swing/shot (AI: move then hit).
            hold = self.movement_hold_delay()
            ax, ay = self.get_visual(attacker.id, attacker.position)
            tx, ty = self.get_visual(target.id, target.position)
            # If attacker is mid-tween, aim from the end of their path (landing cell).
            for move in self.movements:
                if move.entity_id == attacker.id and move.points:
                    ax, ay = move.points[-1]
                    break
            action_name = str(p.get("action_name", ""))
            range_cells = 1
            for action in attacker.actions:
                if action.name == action_name:
                    range_cells = action.range_cells
                    break
            hit = bool(p.get("hit"))
            is_crit = bool(p.get("is_crit"))
            face_right = tx >= ax
            self._poses().trigger_attack(attacker.id, facing_right=face_right)
            aname = action_name.lower()
            if any(w in aname for w in ("fire", "burn", "flame", "огн", "пыла")):
                if self.atmosphere is None:
                    from game.gfx.atmosphere import default_combat

                    self.atmosphere = default_combat()
                self.atmosphere.add_spell_flash(tx, ty, fire=True)  # type: ignore[attr-defined]
            impact_delay = hold + 0.05
            if range_cells <= 1:
                self.flashes.append(MeleeFlash(x=tx, y=ty, delay=hold))
                impact_delay = hold + MELEE_FLASH_DURATION * 0.35
            else:
                self.projectiles.append(
                    Projectile(x0=ax, y0=ay, x1=tx, y1=ty, delay=hold)
                )
                impact_delay = hold + PROJECTILE_DURATION
            if not hit:
                self.floats.append(
                    FloatingText(
                        x=tx,
                        y=ty - 10,
                        text="MISS",
                        color=(160, 160, 170),
                        delay=impact_delay,
                    )
                )
            elif is_crit:
                # Crit shake; damage text comes from DamageDealt
                self.shake = ScreenShake()
            return

        if et == "DamageDealt":
            target = by_id.get(str(p.get("target_id", "")))
            amount = int(p.get("amount", 0))
            critical = bool(p.get("critical"))
            tx, ty = self.get_visual(
                str(p.get("target_id", "")),
                target.position if target else (0, 0),
            )
            if target is not None:
                self._poses().trigger_hurt(target.id, facing_right=True)
            # After move tween + any in-flight projectile toward this impact
            delay = self.movement_hold_delay()
            for proj in self.projectiles:
                if math.hypot(proj.x1 - tx, proj.y1 - ty) < CELL:
                    delay = max(
                        delay,
                        proj.delay + max(0.0, proj.duration - proj.age),
                    )
            if critical:
                self.floats.append(
                    FloatingText(
                        x=tx,
                        y=ty - 8,
                        text=f"CRIT -{amount}!",
                        color=(255, 170, 40),
                        large=True,
                        delay=delay,
                        vy=-50.0,
                    )
                )
                if self.shake is None or self.shake.done:
                    self.shake = ScreenShake()
            else:
                self.floats.append(
                    FloatingText(
                        x=tx,
                        y=ty - 8,
                        text=f"-{amount}",
                        color=(220, 60, 60),
                        delay=delay,
                    )
                )
            return

        if et == "Healed":
            target = by_id.get(str(p.get("target_id", "")))
            amount = int(p.get("amount", 0))
            tx, ty = self.get_visual(
                str(p.get("target_id", "")),
                target.position if target else (0, 0),
            )
            self.heal_rings.append(HealRing(x=tx, y=ty))
            self.floats.append(
                FloatingText(
                    x=tx,
                    y=ty - 8,
                    text=f"+{amount}",
                    color=(80, 220, 120),
                    delay=0.05,
                )
            )
            return

        if et == "AoeResolved":
            origin = p.get("origin") or [0, 0]
            ox = int(origin[0]) if len(origin) > 0 else 0
            oy = int(origin[1]) if len(origin) > 1 else 0
            cx, cy = cell_center((ox, oy))
            radius = int(p.get("radius", 1))
            self.aoe_blasts.append(AoeBlast(x=cx, y=cy, radius_cells=max(1, radius)))
            self.shake = ScreenShake(magnitude=5.0)
            return

        if et == "SavingThrowRolled":
            target = by_id.get(str(p.get("target_id", "")))
            tx, ty = self.get_visual(
                str(p.get("target_id", "")),
                target.position if target else (0, 0),
            )
            success = bool(p.get("success"))
            self.floats.append(
                FloatingText(
                    x=tx + 12,
                    y=ty - 18,
                    text="SAVE" if success else "FAIL",
                    color=(120, 200, 255) if success else (255, 140, 80),
                    delay=0.08,
                )
            )
            return

        if et == "SneakAttackApplied":
            target = by_id.get(str(p.get("target_id", "")))
            amount = int(p.get("amount", 0))
            tx, ty = self.get_visual(
                str(p.get("target_id", "")),
                target.position if target else (0, 0),
            )
            self.floats.append(
                FloatingText(
                    x=tx,
                    y=ty - 22,
                    text=f"SNEAK +{amount}",
                    color=(180, 255, 120),
                    large=True,
                    delay=0.12,
                )
            )
            return

        if et == "EntityDowned":
            target = by_id.get(str(p.get("entity_id", "")))
            tx, ty = self.get_visual(
                str(p.get("entity_id", "")),
                target.position if target else (0, 0),
            )
            self.floats.append(
                FloatingText(
                    x=tx,
                    y=ty - 10,
                    text="DOWN",
                    color=(255, 180, 60),
                    large=True,
                )
            )
            return

        if et == "DeathSaveRolled":
            target = by_id.get(str(p.get("entity_id", "")))
            tx, ty = self.get_visual(
                str(p.get("entity_id", "")),
                target.position if target else (0, 0),
            )
            roll = int(p.get("roll", 0))
            if p.get("revived_with_1hp"):
                text, color = "REVIVED!", (120, 255, 160)
            elif p.get("is_dead"):
                text, color = "DEAD", (200, 40, 40)
            elif p.get("is_stabilized") and int(p.get("successes", 0)) >= 3:
                text, color = f"SAVE {roll} STAB", (140, 200, 255)
            elif roll >= 10:
                text, color = f"SAVE {roll}", (120, 220, 140)
            else:
                text, color = f"FAIL {roll}", (255, 120, 80)
            self.floats.append(
                FloatingText(
                    x=tx,
                    y=ty - 16,
                    text=text,
                    color=color,
                    large=True,
                    delay=0.05,
                )
            )
            return

    def update(self, dt: float) -> None:
        # Movement
        still_moving: list[MovementTween] = []
        for move in self.movements:
            move.update(dt)
            self.visual_pos[move.entity_id] = move.position()
            if not move.done:
                still_moving.append(move)
            else:
                self.visual_pos[move.entity_id] = move.points[-1]
        self.movements = still_moving

        for fx in self.floats:
            fx.update(dt)
        self.floats = [f for f in self.floats if f.alive]

        for fx in self.flashes:
            fx.update(dt)
        self.flashes = [f for f in self.flashes if not f.done]

        for fx in self.projectiles:
            fx.update(dt)
        self.projectiles = [f for f in self.projectiles if not f.done]

        for fx in self.heal_rings:
            fx.update(dt)
        self.heal_rings = [f for f in self.heal_rings if not f.done]

        for fx in self.aoe_blasts:
            fx.update(dt)
        self.aoe_blasts = [f for f in self.aoe_blasts if not f.done]

        if self.shake is not None:
            self.shake.update(dt)
            if self.shake.done:
                self.shake = None

        if self.pose_book is not None:
            self.pose_book.update(dt)  # type: ignore[attr-defined]
        if self.atmosphere is not None:
            self.atmosphere.update(dt, width=1280, height=720)  # type: ignore[attr-defined]

    def draw(self, surface: pygame.Surface, *, shake: tuple[int, int] = (0, 0)) -> None:
        self._ensure_fonts()
        assert self.font is not None and self.font_lg is not None
        ox, oy = shake

        for flash in self.flashes:
            if flash.delay > 0:
                continue
            t = flash.age / max(1e-6, flash.duration)
            alpha = int(220 * (1.0 - t))
            radius = int(8 + 18 * t)
            surf = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(surf, (255, 80, 60, alpha), (radius + 2, radius + 2), radius, 3)
            # arc slash
            pygame.draw.arc(
                surf,
                (255, 240, 220, alpha),
                pygame.Rect(2, 2, radius * 2, radius * 2),
                0.4,
                2.2,
                3,
            )
            surface.blit(surf, (int(flash.x - radius - 2) + ox, int(flash.y - radius - 2) + oy))

        for proj in self.projectiles:
            if proj.delay > 0:
                continue
            px, py = proj.position()
            pygame.draw.circle(surface, proj.color, (int(px) + ox, int(py) + oy), 5)
            pygame.draw.circle(surface, (255, 255, 240), (int(px) + ox, int(py) + oy), 2)
            # short trail
            u = min(1.0, proj.age / max(1e-6, proj.duration))
            tx = proj.x0 + (proj.x1 - proj.x0) * max(0.0, u - 0.15)
            ty = proj.y0 + (proj.y1 - proj.y0) * max(0.0, u - 0.15)
            pygame.draw.line(
                surface,
                (200, 160, 60),
                (int(tx) + ox, int(ty) + oy),
                (int(px) + ox, int(py) + oy),
                2,
            )

        for ring in self.heal_rings:
            t = ring.age / max(1e-6, ring.duration)
            alpha = int(200 * (1.0 - t))
            radius = int(10 + 28 * t)
            surf = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(
                surf, (120, 230, 140, alpha), (radius + 2, radius + 2), radius, 3
            )
            pygame.draw.circle(
                surf, (240, 220, 80, alpha // 2), (radius + 2, radius + 2), max(4, radius // 2), 2
            )
            surface.blit(surf, (int(ring.x - radius - 2) + ox, int(ring.y - radius - 2) + oy))

        for blast in self.aoe_blasts:
            t = blast.age / max(1e-6, blast.duration)
            alpha = int(210 * (1.0 - t))
            max_r = int(CELL * (0.6 + blast.radius_cells) * (0.35 + 0.75 * t))
            surf = pygame.Surface((max_r * 2 + 8, max_r * 2 + 8), pygame.SRCALPHA)
            pygame.draw.circle(
                surf,
                (*blast.color, alpha),
                (max_r + 4, max_r + 4),
                max_r,
                4,
            )
            pygame.draw.circle(
                surf,
                (255, 220, 120, alpha // 2),
                (max_r + 4, max_r + 4),
                max(6, max_r // 2),
                2,
            )
            surface.blit(
                surf,
                (int(blast.x - max_r - 4) + ox, int(blast.y - max_r - 4) + oy),
            )

        for ft in self.floats:
            a = ft.alpha()
            if a <= 0:
                continue
            font = self.font_lg if ft.large else self.font
            glyph = _outline_text(font, ft.text, ft.color)
            glyph.set_alpha(a)
            rect = glyph.get_rect(center=(int(ft.x) + ox, int(ft.y) + oy))
            surface.blit(glyph, rect)

        if self.atmosphere is not None:
            self.atmosphere.draw(surface, camera_x=0, camera_y=0)  # type: ignore[attr-defined]
