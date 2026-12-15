"""Overworld: Village of Barovia (start of Curse of Strahd adaptation)."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game import config
from game.campaign import CampaignState
from game.characters.stats import CharacterSheet
from game.entities.player import Player
from game.gfx.fonts import get_font
from game.scenes.base import Scene
from game.world.map import TileMap


class WorldScene(Scene):
    def __init__(self, sheet: CharacterSheet | None = None) -> None:
        self.campaign = CampaignState.new_game()
        loc = self.campaign.location
        map_id = loc.map_id or "village_barovia"
        self.map = TileMap.load(map_id)
        self.map.ensure_baked()  # pay cost once on enter, not every frame
        spawn_x, spawn_y = self.map.player_spawn_pixels()
        self.player = Player(x=spawn_x, y=spawn_y, sheet=sheet)
        self.camera_x = 0.0
        self.camera_y = 0.0
        self._font = get_font("consolas", 16)
        self._hint = self._font.render(
            "WASD — ходить · здания/туман непроходимы · Esc — меню",
            True,
            config.COLOR_MUTED,
        )
        self._campaign_line = self._font.render(
            self.campaign.summary_line(), True, config.COLOR_TEXT
        )
        self._sheet_line = self._font.render(
            self.player.sheet.summary_line(), True, (210, 200, 170)
        )
        self._poi_cache: dict[str, pygame.Surface] = {}
        self._vignette: pygame.Surface | None = None
        self._update_camera()

    def _get_vignette(self, size: tuple[int, int]) -> pygame.Surface:
        if self._vignette is None or self._vignette.get_size() != size:
            fog = pygame.Surface(size, pygame.SRCALPHA)
            fog.fill((70, 80, 90, 40))
            self._vignette = fog
        return self._vignette

    def _poi_label(self, text: str) -> pygame.Surface:
        cached = self._poi_cache.get(text)
        if cached is None:
            cached = self._font.render(f"[ ] {text}", True, (180, 160, 120))
            self._poi_cache[text] = cached
        return cached

    def _update_camera(self) -> None:
        self.camera_x = self.player.x - config.WINDOW_WIDTH / 2
        self.camera_y = self.player.y - config.WINDOW_HEIGHT / 2
        max_x = max(0.0, self.map.width * config.TILE_SIZE - config.WINDOW_WIDTH)
        max_y = max(0.0, self.map.height * config.TILE_SIZE - config.WINDOW_HEIGHT)
        self.camera_x = max(0.0, min(self.camera_x, max_x))
        self.camera_y = max(0.0, min(self.camera_y, max_y))

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                from game.scenes.boot import BootScene

                return BootScene()
        return None

    def update(self, dt: float) -> Optional[Scene]:
        # Clamp after long frames so first steps after hitch aren't huge jumps
        dt = min(dt, 1.0 / 20.0)
        keys = pygame.key.get_pressed()
        self.player.update(dt, keys, self.map)
        self._update_camera()
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((18, 16, 20))
        self.map.draw(surface, self.camera_x, self.camera_y)
        self.player.draw(surface, self.camera_x, self.camera_y)

        surface.blit(self._get_vignette(surface.get_size()), (0, 0))
        surface.blit(self._campaign_line, (12, 12))
        surface.blit(self._sheet_line, (12, 34))
        surface.blit(self._hint, (12, 56))

        px = int(self.player.x // config.TILE_SIZE)
        py = int(self.player.y // config.TILE_SIZE)
        for poi in self.map.pois:
            if abs(poi.get("x", 0) - px) <= 2 and abs(poi.get("y", 0) - py) <= 2:
                name = str(poi.get("name", poi.get("id")))
                surface.blit(self._poi_label(name), (12, 80))
                break
