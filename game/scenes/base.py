"""Base scene interface."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame


class Scene:
    """One screen/mode of the game. Return a new Scene to switch, or None to stay."""

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional["Scene"]:
        return None

    def update(self, dt: float) -> Optional["Scene"]:
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((20, 20, 28))
