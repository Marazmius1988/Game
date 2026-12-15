"""Cached pygame fonts — never call SysFont every frame."""

from __future__ import annotations

from functools import lru_cache

import pygame


@lru_cache(maxsize=32)
def get_font(name: str = "consolas", size: int = 16) -> pygame.font.Font:
    return pygame.font.SysFont(name, size)
