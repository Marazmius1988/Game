"""Player avatar on the overworld."""

from __future__ import annotations

import pygame

from game import config
from game.characters.stats import CharacterSheet
from game.entities.entity import Entity


class Player(Entity):
    def __init__(self, x: float, y: float, sheet: CharacterSheet | None = None) -> None:
        self.sheet = sheet or CharacterSheet(name="Hero")
        super().__init__(x, y, color=self.sheet.color)
        self.speed = config.PLAYER_SPEED

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper) -> None:
        dx = dy = 0.0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx += 1
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy += 1
        if dx or dy:
            length = (dx * dx + dy * dy) ** 0.5
            self.x += (dx / length) * self.speed * dt
            self.y += (dy / length) * self.speed * dt
