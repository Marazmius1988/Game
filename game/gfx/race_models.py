"""
Side-view character models (map is top-down; avatar is drawn in profile).

Each race has a distinct silhouette drawn procedurally — no external art files yet.
"""

from __future__ import annotations

from functools import lru_cache

import pygame


Color = tuple[int, int, int]


def _skin_shade(base: Color, delta: int) -> Color:
    return (
        max(0, min(255, base[0] + delta)),
        max(0, min(255, base[1] + delta)),
        max(0, min(255, base[2] + delta)),
    )


class RaceModel:
    """Cached side-view frames facing right; flip for left."""

    def __init__(self, race_id: str, scale: int = 3) -> None:
        self.race_id = race_id
        self.scale = scale
        self._idle = self._build(idle=True)
        self._walk_a = self._build(idle=False, step=0)
        self._walk_b = self._build(idle=False, step=1)
        self._idle_l = pygame.transform.flip(self._idle, True, False)
        self._walk_a_l = pygame.transform.flip(self._walk_a, True, False)
        self._walk_b_l = pygame.transform.flip(self._walk_b, True, False)
        self.width = self._idle.get_width()
        self.height = self._idle.get_height()

    def frame(self, *, facing_right: bool, moving: bool, phase: float) -> pygame.Surface:
        if not moving:
            return self._idle if facing_right else self._idle_l
        use_a = int(phase * 8) % 2 == 0
        if facing_right:
            return self._walk_a if use_a else self._walk_b
        return self._walk_a_l if use_a else self._walk_b_l

    def _canvas(self, w: int, h: int) -> pygame.Surface:
        surf = pygame.Surface((w * self.scale, h * self.scale), pygame.SRCALPHA)
        return surf

    def _px(
        self,
        surf: pygame.Surface,
        x: int,
        y: int,
        w: int,
        h: int,
        color: Color,
    ) -> None:
        s = self.scale
        pygame.draw.rect(surf, color, (x * s, y * s, w * s, h * s))

    def _build(self, *, idle: bool, step: int = 0) -> pygame.Surface:
        builders = {
            "human": self._draw_human,
            "tiefling": self._draw_tiefling,
            "gnome": self._draw_gnome,
        }
        drawer = builders.get(self.race_id, self._draw_human)
        return drawer(idle=idle, step=step)

    def _draw_human(self, *, idle: bool, step: int) -> pygame.Surface:
        # Pixel grid ~ 16x24, side view facing right
        surf = self._canvas(16, 24)
        skin: Color = (220, 180, 140)
        hair: Color = (60, 40, 30)
        shirt: Color = (70, 110, 160)
        pants: Color = (40, 45, 70)
        boot: Color = (30, 25, 20)
        outline: Color = (20, 18, 22)

        # legs
        if idle:
            self._px(surf, 6, 16, 3, 5, pants)
            self._px(surf, 9, 16, 3, 5, pants)
            self._px(surf, 6, 21, 3, 2, boot)
            self._px(surf, 9, 21, 3, 2, boot)
        elif step == 0:
            self._px(surf, 5, 16, 3, 5, pants)
            self._px(surf, 10, 16, 3, 5, pants)
            self._px(surf, 4, 21, 3, 2, boot)
            self._px(surf, 11, 21, 3, 2, boot)
        else:
            self._px(surf, 7, 16, 3, 5, pants)
            self._px(surf, 8, 16, 3, 5, pants)
            self._px(surf, 7, 21, 3, 2, boot)
            self._px(surf, 9, 21, 3, 2, boot)

        # torso
        self._px(surf, 5, 9, 7, 7, shirt)
        self._px(surf, 5, 9, 7, 1, outline)
        # arm forward
        self._px(surf, 11, 10, 2, 5, skin)
        # head
        self._px(surf, 6, 3, 6, 6, skin)
        self._px(surf, 6, 2, 6, 2, hair)
        self._px(surf, 5, 3, 1, 3, hair)
        # eye / nose hint
        self._px(surf, 10, 5, 1, 1, outline)
        self._px(surf, 11, 6, 1, 1, _skin_shade(skin, -25))
        return surf

    def _draw_tiefling(self, *, idle: bool, step: int) -> pygame.Surface:
        surf = self._canvas(18, 26)
        skin: Color = (180, 70, 75)
        horn: Color = (40, 30, 35)
        hair: Color = (30, 20, 40)
        shirt: Color = (50, 30, 55)
        pants: Color = (35, 30, 40)
        boot: Color = (25, 20, 22)
        tail: Color = (160, 55, 60)
        outline: Color = (15, 10, 12)

        # tail (behind, left of body)
        self._px(surf, 2, 14, 3, 2, tail)
        self._px(surf, 1, 15, 2, 2, tail)
        self._px(surf, 0, 16, 2, 2, tail)
        self._px(surf, 0, 18, 1, 1, outline)

        if idle:
            self._px(surf, 7, 17, 3, 5, pants)
            self._px(surf, 10, 17, 3, 5, pants)
            self._px(surf, 7, 22, 3, 2, boot)
            self._px(surf, 10, 22, 3, 2, boot)
        elif step == 0:
            self._px(surf, 6, 17, 3, 5, pants)
            self._px(surf, 11, 17, 3, 5, pants)
            self._px(surf, 5, 22, 3, 2, boot)
            self._px(surf, 12, 22, 3, 2, boot)
        else:
            self._px(surf, 8, 17, 3, 5, pants)
            self._px(surf, 9, 17, 3, 5, pants)
            self._px(surf, 8, 22, 3, 2, boot)
            self._px(surf, 10, 22, 3, 2, boot)

        self._px(surf, 6, 10, 7, 7, shirt)
        self._px(surf, 12, 11, 2, 5, skin)
        # head
        self._px(surf, 7, 4, 6, 6, skin)
        self._px(surf, 7, 3, 6, 2, hair)
        # horns curving up/back
        self._px(surf, 7, 1, 2, 3, horn)
        self._px(surf, 6, 0, 2, 2, horn)
        self._px(surf, 11, 1, 2, 3, horn)
        self._px(surf, 12, 0, 2, 2, horn)
        # glowing eye
        self._px(surf, 11, 6, 1, 1, (255, 200, 80))
        self._px(surf, 12, 7, 1, 1, _skin_shade(skin, -30))
        return surf

    def _draw_gnome(self, *, idle: bool, step: int) -> pygame.Surface:
        # Shorter / wider silhouette
        surf = self._canvas(14, 18)
        skin: Color = (230, 190, 150)
        hat: Color = (50, 120, 70)
        beard: Color = (210, 200, 180)
        shirt: Color = (120, 90, 50)
        pants: Color = (60, 50, 40)
        boot: Color = (35, 30, 25)
        outline: Color = (25, 20, 15)

        if idle:
            self._px(surf, 4, 11, 3, 4, pants)
            self._px(surf, 7, 11, 3, 4, pants)
            self._px(surf, 4, 15, 3, 2, boot)
            self._px(surf, 7, 15, 3, 2, boot)
        elif step == 0:
            self._px(surf, 3, 11, 3, 4, pants)
            self._px(surf, 8, 11, 3, 4, pants)
            self._px(surf, 2, 15, 3, 2, boot)
            self._px(surf, 9, 15, 3, 2, boot)
        else:
            self._px(surf, 5, 11, 3, 4, pants)
            self._px(surf, 6, 11, 3, 4, pants)
            self._px(surf, 5, 15, 3, 2, boot)
            self._px(surf, 7, 15, 3, 2, boot)

        self._px(surf, 4, 7, 6, 4, shirt)
        self._px(surf, 9, 8, 2, 3, skin)
        # big head
        self._px(surf, 4, 3, 7, 5, skin)
        # pointed hat
        self._px(surf, 5, 1, 5, 2, hat)
        self._px(surf, 6, 0, 3, 1, hat)
        self._px(surf, 4, 2, 7, 1, hat)
        # nose
        self._px(surf, 10, 5, 2, 2, _skin_shade(skin, -20))
        # beard
        self._px(surf, 5, 7, 5, 2, beard)
        self._px(surf, 10, 4, 1, 1, outline)
        return surf


@lru_cache(maxsize=8)
def get_race_model(race_id: str, scale: int = 3) -> RaceModel:
    return RaceModel(race_id or "human", scale=scale)
