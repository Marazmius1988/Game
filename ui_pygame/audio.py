"""
Procedural combat SFX (no wav/mp3 assets, no numpy).

Generates short ``pygame.mixer.Sound`` buffers with ``array`` + ``math``.
Fails soft if the mixer / audio device is unavailable (tests, headless).
"""

from __future__ import annotations

import array
import math
import random
from typing import Any


SAMPLE_RATE = 22050


class CombatAudio:
    """Lazy procedural sound bank with mute + safe init."""

    def __init__(self) -> None:
        self.enabled = True
        self.available = False
        self._sounds: dict[str, Any] = {}
        self._mixer = None
        self._try_init()

    def _try_init(self) -> None:
        try:
            import pygame

            if not pygame.mixer.get_init():
                pygame.mixer.init(
                    frequency=SAMPLE_RATE,
                    size=-16,
                    channels=1,
                    buffer=512,
                )
            self._mixer = pygame.mixer
            self._sounds = {
                "melee_hit": self._make_melee_hit(),
                "ranged_shot": self._make_ranged_shot(),
                "crit_hit": self._make_crit_hit(),
                "miss": self._make_miss(),
                "aoe_blast": self._make_aoe_blast(),
                "heal": self._make_heal(),
                "victory": self._make_fanfare(up=True),
                "defeat": self._make_fanfare(up=False),
            }
            self.available = True
        except Exception:
            self.available = False
            self._sounds = {}

    def toggle_mute(self) -> bool:
        """Flip mute; returns whether sound is now enabled."""
        self.enabled = not self.enabled
        return self.enabled

    def play(self, key: str) -> None:
        if not self.enabled or not self.available:
            return
        sound = self._sounds.get(key)
        if sound is None:
            return
        try:
            sound.play()
        except Exception:
            pass

    def handle_combat_event(self, event_type: str, payload: dict | None = None) -> None:
        p = payload or {}
        if event_type == "AttackRolled":
            if p.get("is_crit") and p.get("hit"):
                self.play("crit_hit")
            elif not p.get("hit"):
                self.play("miss")
            else:
                # Prefer ranged cue when faces suggest projectile (range inferred by caller optional)
                self.play("melee_hit")
            return
        if event_type == "OpportunityAttackTriggered":
            self.play("melee_hit")
            return
        if event_type == "AoeResolved":
            self.play("aoe_blast")
            return
        if event_type == "Healed":
            self.play("heal")
            return
        if event_type == "CombatEnded":
            if p.get("winning_team"):
                # Player team id is typically "players"
                from combat_engine.loader import PLAYER_TEAM

                if p.get("winning_team") == PLAYER_TEAM:
                    self.play("victory")
                else:
                    self.play("defeat")
            else:
                self.play("defeat")
            return

    def play_ranged_shot(self) -> None:
        self.play("ranged_shot")

    # --- generators ----------------------------------------------------------

    def _sound_from_samples(self, samples: array.array) -> Any:
        import pygame

        return pygame.mixer.Sound(buffer=samples.tobytes())

    def _silence(self, n: int) -> array.array:
        return array.array("h", [0] * n)

    def _mix(self, *parts: array.array) -> array.array:
        if not parts:
            return array.array("h")
        n = max(len(p) for p in parts)
        out = array.array("h", [0] * n)
        for part in parts:
            for i, v in enumerate(part):
                s = out[i] + v
                out[i] = max(-32767, min(32767, s))
        return out

    def _tone(
        self,
        freq: float,
        duration: float,
        *,
        volume: float = 0.35,
        decay: bool = True,
    ) -> array.array:
        n = max(1, int(SAMPLE_RATE * duration))
        out = array.array("h")
        for i in range(n):
            t = i / SAMPLE_RATE
            env = (1.0 - i / n) if decay else 1.0
            sample = volume * env * math.sin(2 * math.pi * freq * t)
            out.append(int(sample * 32767))
        return out

    def _noise(self, duration: float, *, volume: float = 0.2) -> array.array:
        n = max(1, int(SAMPLE_RATE * duration))
        rng = random.Random(42)
        out = array.array("h")
        for i in range(n):
            env = 1.0 - i / n
            sample = volume * env * (rng.random() * 2 - 1)
            out.append(int(sample * 32767))
        return out

    def _chirp(
        self,
        f0: float,
        f1: float,
        duration: float,
        *,
        volume: float = 0.3,
    ) -> array.array:
        n = max(1, int(SAMPLE_RATE * duration))
        out = array.array("h")
        phase = 0.0
        for i in range(n):
            t = i / n
            freq = f0 + (f1 - f0) * t
            phase += 2 * math.pi * freq / SAMPLE_RATE
            env = 1.0 - t
            out.append(int(volume * env * math.sin(phase) * 32767))
        return out

    def _make_melee_hit(self) -> Any:
        thump = self._tone(90, 0.08, volume=0.45)
        click = self._tone(220, 0.04, volume=0.25)
        noise = self._noise(0.06, volume=0.18)
        return self._sound_from_samples(self._mix(thump, click, noise))

    def _make_ranged_shot(self) -> Any:
        return self._sound_from_samples(self._chirp(1200, 280, 0.12, volume=0.28))

    def _make_crit_hit(self) -> Any:
        a = self._tone(140, 0.07, volume=0.5)
        b = self._tone(280, 0.09, volume=0.4)
        ring = self._tone(880, 0.12, volume=0.22)
        pad = self._silence(int(0.04 * SAMPLE_RATE))
        combined = array.array("h")
        combined.extend(a)
        combined.extend(pad)
        combined.extend(self._mix(b, ring))
        return self._sound_from_samples(combined)

    def _make_miss(self) -> Any:
        return self._sound_from_samples(self._chirp(400, 180, 0.08, volume=0.15))

    def _make_aoe_blast(self) -> Any:
        rumble = self._tone(55, 0.35, volume=0.5)
        mid = self._tone(110, 0.22, volume=0.3)
        noise = self._noise(0.25, volume=0.22)
        return self._sound_from_samples(self._mix(rumble, mid, noise))

    def _make_heal(self) -> Any:
        notes = [
            self._tone(523.25, 0.12, volume=0.22),  # C5
            self._tone(659.25, 0.12, volume=0.22),  # E5
            self._tone(783.99, 0.18, volume=0.25),  # G5
        ]
        gap = self._silence(int(0.03 * SAMPLE_RATE))
        out = array.array("h")
        for i, note in enumerate(notes):
            if i:
                out.extend(gap)
            out.extend(note)
        return self._sound_from_samples(out)

    def _make_fanfare(self, *, up: bool) -> Any:
        if up:
            freqs = (392.0, 523.25, 659.25)
        else:
            freqs = (523.25, 392.0, 311.13)
        gap = self._silence(int(0.04 * SAMPLE_RATE))
        out = array.array("h")
        for i, f in enumerate(freqs):
            if i:
                out.extend(gap)
            out.extend(self._tone(f, 0.14, volume=0.28))
        return self._sound_from_samples(out)


# Module-level singleton for convenience (safe to construct before display)
_AUDIO: CombatAudio | None = None


def get_audio() -> CombatAudio:
    global _AUDIO
    if _AUDIO is None:
        _AUDIO = CombatAudio()
    return _AUDIO
