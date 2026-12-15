"""Overworld: Village of Barovia (start of Curse of Strahd adaptation)."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game import config
from game.campaign import CampaignState
from game.characters.stats import CharacterSheet
from game.entities.player import Player
from game.scenes.base import Scene
from game.world.map import TileMap


class WorldScene(Scene):
    def __init__(self, sheet: CharacterSheet | None = None) -> None:
        self.campaign = CampaignState.new_game()
        loc = self.campaign.location
        map_id = loc.map_id or "village_barovia"
        self.map = TileMap.load(map_id)
        spawn_x, spawn_y = self.map.player_spawn_pixels()
        self.player = Player(x=spawn_x, y=spawn_y, sheet=sheet)
        self.camera_x = 0.0
        self.camera_y = 0.0
        self._update_camera()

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
        keys = pygame.key.get_pressed()
        self.player.update(dt, keys, self.map)
        self._update_camera()
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((18, 16, 20))
        self.map.draw(surface, self.camera_x, self.camera_y)

        # Draw player in camera space
        rect = self.player.rect.move(int(-self.camera_x), int(-self.camera_y))
        pygame.draw.rect(surface, self.player.color, rect)

        # Fog vignette
        fog = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        fog.fill((70, 80, 90, 50))
        surface.blit(fog, (0, 0))

        font = pygame.font.SysFont("consolas", 16)
        surface.blit(
            font.render(self.campaign.summary_line(), True, config.COLOR_TEXT),
            (12, 12),
        )
        surface.blit(
            font.render(self.player.sheet.summary_line(), True, (210, 200, 170)),
            (12, 34),
        )
        surface.blit(
            font.render("WASD — ходить · здания/туман непроходимы · Esc — меню", True, config.COLOR_MUTED),
            (12, 56),
        )

        # Nearby POI hint
        px = int(self.player.x // config.TILE_SIZE)
        py = int(self.player.y // config.TILE_SIZE)
        for poi in self.map.pois:
            if abs(poi.get("x", 0) - px) <= 2 and abs(poi.get("y", 0) - py) <= 2:
                surface.blit(
                    font.render(f"[ ] {poi.get('name', poi.get('id'))}", True, (180, 160, 120)),
                    (12, 80),
                )
                break
