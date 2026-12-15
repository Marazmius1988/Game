"""
Sprite animation controller for idle / walk / attack / hurt cycles.

Works with CharacterSprite frame banks; no pygame outside of Surface usage
already owned by callers. Safe for World, Interior, and Combat scenes.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pygame

from game.gfx.character_sprites import CharacterSprite


Pose = str  # idle | walk | attack | hurt


@dataclass
class SpriteAnimator:
    """Advances pose timers and picks the correct cached frame."""

    sprite: CharacterSprite
    pose: Pose = "idle"
    facing_right: bool = True
    phase: float = 0.0
    _pose_timer: float = 0.0
    _pose_hold: float = 0.0
    _queued: Pose | None = None

    # Seconds per full cycle
    IDLE_HZ: float = 4.0
    WALK_HZ: float = 8.0
    ATTACK_HOLD: float = 0.28
    HURT_HOLD: float = 0.18

    def set_facing(self, facing_right: bool) -> None:
        self.facing_right = facing_right

    def face_toward(self, dx: float) -> None:
        if dx < -0.01:
            self.facing_right = False
        elif dx > 0.01:
            self.facing_right = True

    def play_attack(self) -> None:
        self.pose = "attack"
        self._pose_timer = 0.0
        self._pose_hold = self.ATTACK_HOLD
        self.phase = 0.0

    def play_hurt(self) -> None:
        # Hurt interrupts briefly; resume previous after hold
        if self.pose != "hurt":
            self._queued = self.pose if self.pose in {"idle", "walk"} else "idle"
        self.pose = "hurt"
        self._pose_timer = 0.0
        self._pose_hold = self.HURT_HOLD
        self.phase = 0.0

    def update(self, dt: float, *, moving: bool = False) -> None:
        dt = max(0.0, min(dt, 0.05))
        if self.pose in {"attack", "hurt"}:
            self._pose_timer += dt
            # advance attack frames across hold
            if self.pose == "attack":
                self.phase = min(0.999, self._pose_timer / max(0.001, self._pose_hold))
            else:
                self.phase = min(0.999, self._pose_timer / max(0.001, self._pose_hold))
            if self._pose_timer >= self._pose_hold:
                self.pose = self._queued or ("walk" if moving else "idle")
                self._queued = None
                self._pose_timer = 0.0
                self.phase = 0.0
            return

        if moving:
            self.pose = "walk"
            self.phase = (self.phase + dt * self.WALK_HZ) % 1.0
        else:
            self.pose = "idle"
            self.phase = (self.phase + dt * self.IDLE_HZ) % 1.0

    def frame(self) -> pygame.Surface:
        return self.sprite.frame(
            facing_right=self.facing_right,
            moving=self.pose == "walk",
            phase=self.phase,
            pose=self.pose,
        )


@dataclass
class CombatPoseBook:
    """Per-entity pose overrides for combat renderer (attack/hurt flashes)."""

    poses: dict[str, tuple[Pose, float, bool]] = field(default_factory=dict)
    # id -> (pose, remaining_sec, facing_right)

    def trigger_attack(self, entity_id: str, *, facing_right: bool = True, hold: float = 0.28) -> None:
        self.poses[entity_id] = ("attack", hold, facing_right)

    def trigger_hurt(self, entity_id: str, *, facing_right: bool = True, hold: float = 0.18) -> None:
        self.poses[entity_id] = ("hurt", hold, facing_right)

    def update(self, dt: float) -> None:
        dead: list[str] = []
        for eid, (pose, rem, face) in self.poses.items():
            rem -= dt
            if rem <= 0:
                dead.append(eid)
            else:
                self.poses[eid] = (pose, rem, face)
        for eid in dead:
            del self.poses[eid]

    def get(self, entity_id: str) -> tuple[Pose, bool] | None:
        hit = self.poses.get(entity_id)
        if hit is None:
            return None
        return hit[0], hit[2]
