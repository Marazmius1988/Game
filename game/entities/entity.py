"""Base drawable/movable entity."""

from __future__ import annotations

import pygame


class Entity:
    def __init__(self, x: float, y: float, w: int = 28, h: int = 28, color=(220, 200, 80)) -> None:
        self.x = float(x)
        self.y = float(y)
        self.w = w
        self.h = h
        self.color = color

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x - self.w / 2), int(self.y - self.h / 2), self.w, self.h)

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, self.color, self.rect)
