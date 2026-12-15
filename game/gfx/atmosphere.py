"""
Dynamic atmosphere: warm light pools, fog drifts, indoor dust motes.

Drawn as an overlay after the world / interior / combat grid. Fully procedural.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import pygame

from game.gfx import pixel_art as pa


@dataclass
class _Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    kind: str  # fog | dust | spark
    size: int = 2


@dataclass
class _Light:
    x: float
    y: float
    radius: float
    color: tuple[int, int, int]
    flicker: float = 1.0
    phase: float = 0.0


@dataclass
class Atmosphere:
    """Stateful overlay for one scene (world / interior / combat)."""

    mode: str = "outdoor"  # outdoor | interior | combat
    lights: list[_Light] = field(default_factory=list)
    particles: list[_Particle] = field(default_factory=list)
    _time: float = 0.0
    _fog_layer: pygame.Surface | None = None
    _fog_size: tuple[int, int] = (0, 0)
    _rng: random.Random = field(default_factory=lambda: random.Random(1337))

    def clear_lights(self) -> None:
        self.lights.clear()

    def add_light(
        self,
        x: float,
        y: float,
        *,
        radius: float = 80,
        color: tuple[int, int, int] | None = None,
        flicker: float = 1.0,
    ) -> None:
        self.lights.append(
            _Light(
                x=x,
                y=y,
                radius=radius,
                color=color or pa.PALETTE["amber"],
                flicker=flicker,
                phase=self._rng.random() * math.tau,
            )
        )

    def add_spell_flash(self, x: float, y: float, *, fire: bool = True) -> None:
        col = pa.PALETTE["flame"] if fire else pa.PALETTE["mist_lit"]
        self.add_light(x, y, radius=110, color=col, flicker=2.5)
        for _ in range(8):
            self.particles.append(
                _Particle(
                    x=x + self._rng.uniform(-10, 10),
                    y=y + self._rng.uniform(-10, 10),
                    vx=self._rng.uniform(-30, 30),
                    vy=self._rng.uniform(-50, -10),
                    life=self._rng.uniform(0.3, 0.7),
                    kind="spark",
                    size=2,
                )
            )

    def update(self, dt: float, *, width: int, height: int) -> None:
        self._time += dt
        # spawn ambient particles
        if self.mode == "outdoor":
            if len(self.particles) < 40 and self._rng.random() < 0.35:
                self.particles.append(
                    _Particle(
                        x=self._rng.uniform(0, width),
                        y=self._rng.uniform(0, height),
                        vx=self._rng.uniform(8, 22),
                        vy=self._rng.uniform(-4, 4),
                        life=self._rng.uniform(3.0, 7.0),
                        kind="fog",
                        size=self._rng.randint(10, 28),
                    )
                )
        else:
            if len(self.particles) < 25 and self._rng.random() < 0.2:
                self.particles.append(
                    _Particle(
                        x=self._rng.uniform(0, width),
                        y=self._rng.uniform(0, height),
                        vx=self._rng.uniform(-6, 6),
                        vy=self._rng.uniform(-12, -2),
                        life=self._rng.uniform(2.0, 5.0),
                        kind="dust",
                        size=1,
                    )
                )

        alive: list[_Particle] = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0:
                continue
            p.x += p.vx * dt
            p.y += p.vy * dt
            if p.kind == "fog":
                p.x = p.x % (width + 40) - 20
            alive.append(p)
        self.particles = alive

        # expire spell lights with high flicker
        kept: list[_Light] = []
        for L in self.lights:
            L.phase += dt * (3.0 + L.flicker)
            if L.flicker > 2.0:
                L.radius *= 0.92
                if L.radius < 12:
                    continue
            kept.append(L)
        self.lights = kept

    def draw(
        self,
        surface: pygame.Surface,
        *,
        camera_x: float = 0.0,
        camera_y: float = 0.0,
    ) -> None:
        w, h = surface.get_size()
        # particles
        for p in self.particles:
            sx = int(p.x - (camera_x if self.mode != "combat" else 0))
            sy = int(p.y - (camera_y if self.mode != "combat" else 0))
            if p.kind == "fog":
                alpha = max(20, min(70, int(40 * min(1.0, p.life))))
                fog = pygame.Surface((p.size * 2, p.size), pygame.SRCALPHA)
                pygame.draw.ellipse(fog, (*pa.PALETTE["mist"], alpha), fog.get_rect())
                surface.blit(fog, (sx, sy))
            elif p.kind == "dust":
                surface.set_at(
                    (max(0, min(w - 1, sx)), max(0, min(h - 1, sy))),
                    (*pa.PALETTE["spark"], 120),
                )
            else:  # spark
                pygame.draw.circle(surface, pa.PALETTE["flame"], (sx, sy), p.size)

        if not self.lights:
            return

        # multiplicative-ish dark overlay with punched light holes
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        base_alpha = 70 if self.mode == "interior" else (50 if self.mode == "combat" else 35)
        overlay.fill((10, 12, 18, base_alpha))
        for L in self.lights:
            sx = int(L.x - camera_x)
            sy = int(L.y - camera_y)
            flicker = 0.85 + 0.15 * math.sin(L.phase * L.flicker)
            rad = max(8, int(L.radius * flicker))
            # subtract light by blitting glowing circles with BLEND
            glow = pygame.Surface((rad * 2, rad * 2), pygame.SRCALPHA)
            for i, a in ((rad, 40), (int(rad * 0.65), 70), (int(rad * 0.35), 110)):
                pygame.draw.circle(glow, (*L.color, a), (rad, rad), max(2, i))
            # cut darkness
            cut = pygame.Surface((rad * 2, rad * 2), pygame.SRCALPHA)
            pygame.draw.circle(cut, (0, 0, 0, 0), (rad, rad), rad)
            # soft erase: draw transparent circle onto overlay via special flag
            pygame.draw.circle(overlay, (10, 12, 18, 0), (sx, sy), rad)
            surface.blit(glow, (sx - rad, sy - rad), special_flags=pygame.BLEND_RGBA_ADD)

        surface.blit(overlay, (0, 0))


def default_outdoor() -> Atmosphere:
    return Atmosphere(mode="outdoor")


def default_interior() -> Atmosphere:
    return Atmosphere(mode="interior")


def default_combat() -> Atmosphere:
    return Atmosphere(mode="combat")
