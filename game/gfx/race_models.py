"""
Side-view character models (map is top-down; avatar is drawn in profile).

Delegates to character_sprites so race + class gear stay consistent.
"""

from __future__ import annotations

from functools import lru_cache

import pygame

from game.gfx.character_sprites import CharacterSprite, get_sprite


class RaceModel:
    """Cached side-view frames facing right; flip for left."""

    def __init__(self, race_id: str, scale: int = 3, class_id: str = "warrior") -> None:
        self.race_id = race_id or "human"
        self.class_id = class_id or "warrior"
        self.scale = scale
        self._sprite: CharacterSprite = get_sprite(
            self.race_id,
            self.class_id,
            scale,
            features=_default_features(self.race_id, self.class_id),
        )
        self.width = self._sprite.width
        self.height = self._sprite.height

    def frame(
        self,
        *,
        facing_right: bool,
        moving: bool,
        phase: float,
        pose: str | None = None,
    ) -> pygame.Surface:
        return self._sprite.frame(
            facing_right=facing_right,
            moving=moving,
            phase=phase,
            pose=pose,
        )

    def portrait(self) -> pygame.Surface:
        return self._sprite.portrait()


def _default_features(race_id: str, class_id: str) -> tuple[str, ...]:
    feats: list[str] = []
    if race_id == "tiefling":
        feats.append("horns")
    if class_id == "warrior":
        feats += ["sword", "shield"]
    elif class_id == "mage":
        feats += ["staff", "robe"]
    elif class_id == "rogue":
        feats += ["dagger", "hood"]
    elif class_id == "cleric":
        feats += ["holy_symbol", "robe"]
    elif class_id == "barbarian":
        feats += ["axe", "muscle"]
    elif class_id == "ranger":
        feats += ["bow", "cloak"]
    elif class_id == "noble":
        feats += ["rapier", "dress"]
    return tuple(feats)


@lru_cache(maxsize=32)
def get_race_model(race_id: str, scale: int = 3, class_id: str = "warrior") -> RaceModel:
    return RaceModel(race_id or "human", scale=scale, class_id=class_id or "warrior")
