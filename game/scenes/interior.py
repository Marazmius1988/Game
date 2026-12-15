"""Inside a building: walk, examine objects, exit via door or Esc."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Sequence

import pygame

from game import config
from game.entities.player import Player
from game.gfx.fonts import get_font
from game.scenes.base import Scene
from game.world.interior import InteriorMap, get_interior

if TYPE_CHECKING:
    from game.scenes.world import WorldScene


class InteriorScene(Scene):
    def __init__(self, world: "WorldScene", interior_id: str) -> None:
        self.world = world
        self.interior: InteriorMap = get_interior(interior_id)
        self.interior.ensure_baked()
        sx, sy = self.interior.spawn_pixels()
        self.player = Player(x=sx, y=sy, sheet=world.player.sheet)
        self.camera_x = 0.0
        self.camera_y = 0.0
        self._font = get_font("consolas", 16)
        self._hint = self._font.render(
            "WASD — ходить · E — осмотреть · у двери E/Esc — выйти",
            True,
            config.COLOR_MUTED,
        )
        self._msg = ""
        self._msg_timer = 0.0
        self._cache: dict[str, pygame.Surface] = {}
        self._update_camera()

    def _label(self, text: str, color) -> pygame.Surface:
        key = f"{text}|{color}"
        if key not in self._cache:
            self._cache[key] = self._font.render(text, True, color)
        return self._cache[key]

    def _update_camera(self) -> None:
        self.camera_x = self.player.x - config.WINDOW_WIDTH / 2
        self.camera_y = self.player.y - config.WINDOW_HEIGHT / 2
        max_x = max(0.0, self.interior.width * config.TILE_SIZE - config.WINDOW_WIDTH)
        max_y = max(0.0, self.interior.height * config.TILE_SIZE - config.WINDOW_HEIGHT)
        self.camera_x = max(0.0, min(self.camera_x, max_x))
        self.camera_y = max(0.0, min(self.camera_y, max_y))

    def _tile(self) -> tuple[int, int]:
        return (
            int(self.player.x // config.TILE_SIZE),
            int(self.player.y // config.TILE_SIZE),
        )

    def _exit_to_world(self) -> "WorldScene":
        # Place player just outside the building footprint (south of door)
        b = next((x for x in self.world.map.buildings if x.id == self.interior.building_id), None)
        if b is not None:
            self.world.player.x = (b.x + b.w / 2) * config.TILE_SIZE
            self.world.player.y = (b.y + b.h + 0.6) * config.TILE_SIZE
        self.world.player.sheet = self.player.sheet
        self.world._status_msg = f"Вы вышли: {self.interior.name}"
        self.world._status_timer = 2.0
        return self.world

    def _examine(self) -> Optional[Scene]:
        tx, ty = self._tile()
        if self.interior.is_exit(tx, ty):
            return self._exit_to_world()
        obj = self.interior.object_at(tx, ty, radius=1)
        if obj is None:
            self._msg = "Пусто."
            self._msg_timer = 1.5
            return None
        self._msg = obj.examine or obj.name
        self._msg_timer = 5.0
        return None

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if event.type != pygame.KEYDOWN:
                continue
            if event.key == pygame.K_ESCAPE:
                return self._exit_to_world()
            if event.key == pygame.K_e:
                return self._examine()
        return None

    def update(self, dt: float) -> Optional[Scene]:
        dt = min(dt, 1.0 / 20.0)
        keys = pygame.key.get_pressed()
        self.player.update(dt, keys, self.interior)  # type: ignore[arg-type]
        self._update_camera()
        if self._msg_timer > 0:
            self._msg_timer = max(0.0, self._msg_timer - dt)
            if self._msg_timer <= 0:
                self._msg = ""
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((12, 10, 14))
        self.interior.draw(surface, self.camera_x, self.camera_y)
        self.player.draw(surface, self.camera_x, self.camera_y)

        surface.blit(self._hint, (12, 12))
        tx, ty = self._tile()
        obj = self.interior.object_at(tx, ty, radius=1)
        if self.interior.is_exit(tx, ty):
            surface.blit(self._label("E — выйти на улицу", (180, 200, 160)), (12, 36))
        elif obj is not None:
            surface.blit(self._label(f"E — {obj.name}", (180, 160, 120)), (12, 36))

        if self._msg:
            # wrap-ish: single line truncated
            text = self._msg if len(self._msg) < 110 else self._msg[:107] + "…"
            surface.blit(self._label(text, (230, 210, 170)), (12, 60))
