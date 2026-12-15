"""Player avatar on the overworld (side-view race model on a top-down map)."""

from __future__ import annotations

import pygame

from game import config
from game.characters.stats import CharacterSheet
from game.entities.entity import Entity
from game.gfx.animator import SpriteAnimator
from game.gfx.race_models import RaceModel, get_race_model


class Player(Entity):
    def __init__(self, x: float, y: float, sheet: CharacterSheet | None = None) -> None:
        self.sheet = sheet or CharacterSheet(name="Hero")
        self.model: RaceModel = get_race_model(
            self.sheet.race_id or "human",
            scale=3,
            class_id=self.sheet.class_id or "warrior",
        )
        # Collision footprint smaller than visual; gnome is shorter visually
        footprint = 18 if self.sheet.race_id == "gnome" else 22
        super().__init__(x, y, w=footprint, h=footprint, color=self.sheet.color)
        self.speed = config.PLAYER_SPEED
        self.facing_right = True
        self.moving = False
        self.anim_phase = 0.0
        self.animator = SpriteAnimator(sprite=self.model._sprite, facing_right=True)
        self._shadow = pygame.Surface((self.model.width, 6), pygame.SRCALPHA)
        pygame.draw.ellipse(self._shadow, (0, 0, 0, 70), self._shadow.get_rect())

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper, tilemap=None) -> None:
        dx = dy = 0.0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx += 1
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy += 1

        self.moving = bool(dx or dy)
        if dx < 0:
            self.facing_right = False
        elif dx > 0:
            self.facing_right = True

        self.animator.set_facing(self.facing_right)
        self.animator.update(dt, moving=self.moving)
        self.anim_phase = self.animator.phase

        if self.moving:
            length = (dx * dx + dy * dy) ** 0.5
            nx = self.x + (dx / length) * self.speed * dt
            ny = self.y + (dy / length) * self.speed * dt
            if tilemap is None:
                self.x, self.y = nx, ny
            else:
                if not self._blocked(tilemap, nx, self.y):
                    self.x = nx
                if not self._blocked(tilemap, self.x, ny):
                    self.y = ny

    def draw(self, surface: pygame.Surface, camera_x: float = 0.0, camera_y: float = 0.0) -> None:
        frame = self.animator.frame()
        # Anchor at feet / center-bottom of entity
        dest = frame.get_rect(
            midbottom=(int(self.x - camera_x), int(self.y - camera_y + self.h / 2))
        )
        surface.blit(self._shadow, self._shadow.get_rect(center=(dest.centerx, dest.bottom - 2)))
        surface.blit(frame, dest)

    def _blocked(self, tilemap, x: float, y: float) -> bool:
        half_w = self.w * 0.35
        half_h = self.h * 0.35
        points = (
            (x - half_w, y - half_h),
            (x + half_w, y - half_h),
            (x - half_w, y + half_h),
            (x + half_w, y + half_h),
        )
        ts = getattr(tilemap, "tile_size", config.TILE_SIZE)
        for px, py in points:
            tx = int(px // ts)
            ty = int(py // ts)
            if tilemap.blocks(tx, ty):
                return True
        return False
