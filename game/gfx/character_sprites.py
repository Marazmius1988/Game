"""
Procedural side-view sprites by race / class / appearance features.

Used by player, map NPCs, interior objects, and combat UI.
No external art files — pure pygame pixel drawing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Sequence

import pygame

from game.gameplay.characters_catalog import AppearanceDef, try_get_character


Color = tuple[int, int, int]


def _shade(c: Color, d: int) -> Color:
    return (
        max(0, min(255, c[0] + d)),
        max(0, min(255, c[1] + d)),
        max(0, min(255, c[2] + d)),
    )


# Default class outfit accents when appearance omits outfit
_CLASS_OUTFIT: dict[str, Color] = {
    "mage": (70, 50, 110),
    "warrior": (70, 90, 130),
    "rogue": (50, 70, 55),
    "cleric": (200, 190, 170),
    "barbarian": (110, 70, 50),
    "ranger": (60, 90, 55),
    "noble": (120, 50, 70),
    "merchant": (100, 80, 40),
    "commoner": (90, 85, 70),
    "bartender": (90, 70, 55),
    "strongman": (70, 70, 80),
    "child": (130, 100, 120),
    "monster": (80, 80, 80),
}

_RACE_SKIN: dict[str, Color] = {
    "human": (220, 180, 140),
    "tiefling": (180, 70, 75),
    "gnome": (230, 190, 150),
    "elf": (230, 200, 175),
    "dwarf": (200, 150, 110),
    "half_elf": (225, 190, 160),
    "halfling": (225, 185, 145),
    "vistani": (185, 140, 110),
    "undead": (110, 130, 100),
    "construct": (140, 145, 155),
    "beast": (90, 80, 70),
    "spirit": (180, 200, 210),
    "goblinoid": (90, 140, 70),
}


@dataclass(frozen=True)
class SpriteSpec:
    race_id: str = "human"
    class_id: str = "warrior"
    skin: Color | None = None
    hair: Color | None = None
    outfit: Color | None = None
    features: tuple[str, ...] = ()
    scale: int = 3

    @property
    def skin_c(self) -> Color:
        return self.skin or _RACE_SKIN.get(self.race_id, (210, 170, 140))

    @property
    def hair_c(self) -> Color:
        return self.hair or (50, 40, 35)

    @property
    def outfit_c(self) -> Color:
        return self.outfit or _CLASS_OUTFIT.get(self.class_id, (80, 90, 110))


def spec_from_character_id(character_id: str, *, scale: int = 3) -> SpriteSpec | None:
    c = try_get_character(character_id)
    if c is None or c.appearance is None:
        return None
    a = c.appearance
    return SpriteSpec(
        race_id=c.race_id,
        class_id=c.class_id,
        skin=a.skin,
        hair=a.hair,
        outfit=a.outfit,
        features=a.features,
        scale=scale,
    )


def features_for_class(class_id: str) -> tuple[str, ...]:
    """Default gear tags for procedural class look."""
    cid = (class_id or "warrior").strip().lower()
    mapping: dict[str, tuple[str, ...]] = {
        "warrior": ("sword", "shield"),
        "mage": ("staff", "robe"),
        "rogue": ("dagger", "hood"),
        "cleric": ("holy_symbol", "robe"),
        "barbarian": ("axe", "muscle"),
        "ranger": ("bow", "cloak"),
        "noble": ("rapier", "dress"),
    }
    return mapping.get(cid, ())


def encode_pc_visual(race_id: str, class_id: str) -> str:
    """Stable visual_id for player/companion sheets without cast entries."""
    return f"pc:{(race_id or 'human').strip()}:{(class_id or 'warrior').strip()}"


def parse_pc_visual(visual_id: str) -> tuple[str, str] | None:
    """Return (race_id, class_id) for ``pc:race:class`` tokens."""
    raw = (visual_id or "").strip()
    if not raw.startswith("pc:"):
        return None
    parts = raw.split(":")
    if len(parts) < 3:
        return None
    return parts[1] or "human", parts[2] or "warrior"


def spec_from_sheet(sheet, *, scale: int = 3) -> SpriteSpec:
    features = features_for_class(sheet.class_id)
    return SpriteSpec(
        race_id=sheet.race_id or "human",
        class_id=sheet.class_id or "warrior",
        outfit=tuple(sheet.color) if sheet.color else None,  # type: ignore[arg-type]
        features=features,
        scale=scale,
    )


class CharacterSprite:
    """Cached idle / walk frames facing right; flip for left."""

    def __init__(self, spec: SpriteSpec) -> None:
        self.spec = spec
        self._idle = self._build(idle=True)
        self._walk_a = self._build(idle=False, step=0)
        self._walk_b = self._build(idle=False, step=1)
        self._idle_l = pygame.transform.flip(self._idle, True, False)
        self._walk_a_l = pygame.transform.flip(self._walk_a, True, False)
        self._walk_b_l = pygame.transform.flip(self._walk_b, True, False)
        self.width = self._idle.get_width()
        self.height = self._idle.get_height()

    def frame(self, *, facing_right: bool = True, moving: bool = False, phase: float = 0.0) -> pygame.Surface:
        if not moving:
            return self._idle if facing_right else self._idle_l
        use_a = int(phase * 8) % 2 == 0
        if facing_right:
            return self._walk_a if use_a else self._walk_b
        return self._walk_a_l if use_a else self._walk_b_l

    def portrait(self) -> pygame.Surface:
        return self._idle

    def _canvas(self, w: int, h: int) -> pygame.Surface:
        return pygame.Surface((w * self.spec.scale, h * self.spec.scale), pygame.SRCALPHA)

    def _px(self, surf: pygame.Surface, x: int, y: int, w: int, h: int, color: Color) -> None:
        s = self.spec.scale
        pygame.draw.rect(surf, color, (x * s, y * s, w * s, h * s))

    def _px3(
        self,
        surf: pygame.Surface,
        x: int,
        y: int,
        w: int,
        h: int,
        color: Color,
        *,
        lit: bool = True,
    ) -> None:
        """Filled block with top highlight and bottom shade for readable depth."""
        self._px(surf, x, y, w, h, color)
        if w >= 2 and h >= 2 and lit:
            self._px(surf, x, y, w, 1, _shade(color, 28))
            self._px(surf, x, y + h - 1, w, 1, _shade(color, -28))
            if w >= 3:
                self._px(surf, x, y + 1, 1, max(1, h - 2), _shade(color, 14))

    def _has(self, *names: str) -> bool:
        feats = set(self.spec.features)
        return any(n in feats for n in names)

    def _build(self, *, idle: bool, step: int = 0) -> pygame.Surface:
        race = self.spec.race_id
        if self._has("broom") or race == "construct" and self._has("broom"):
            return self._draw_broom()
        if self._has("quadruped") or race == "beast":
            return self._draw_wolf(idle=idle, step=step)
        if self._has("shadow_form"):
            return self._draw_shadow()
        if self._has("armor_shell") or (race == "construct" and self._has("empty_helm")):
            return self._draw_armor(idle=idle, step=step)
        if self._has("child") or self.spec.class_id == "child":
            return self._draw_humanoid(idle=idle, step=step, child=True)
        return self._draw_humanoid(idle=idle, step=step, child=False)

    def _draw_broom(self) -> pygame.Surface:
        surf = self._canvas(16, 26)
        wood = self.spec.outfit_c
        bristle = _shade(self.spec.hair_c, 20)
        self._px3(surf, 7, 1, 2, 16, wood)
        self._px(surf, 7, 1, 1, 16, _shade(wood, 20))
        # bound bristles
        self._px3(surf, 3, 16, 10, 3, bristle)
        self._px3(surf, 2, 19, 12, 3, _shade(bristle, -10))
        self._px(surf, 4, 22, 8, 2, _shade(bristle, -25))
        for i in range(5):
            self._px(surf, 3 + i * 2, 22, 1, 3, _shade(bristle, -15 + i * 3))
        self._px(surf, 6, 15, 4, 1, (90, 70, 40))
        return surf

    def _draw_wolf(self, *, idle: bool, step: int) -> pygame.Surface:
        surf = self._canvas(24, 18)
        fur = self.spec.skin_c
        dark = _shade(fur, -30)
        belly = _shade(fur, 18)
        eye = (220, 200, 80)
        self._px3(surf, 4, 6, 12, 6, fur)
        self._px(surf, 6, 9, 8, 2, belly)
        self._px3(surf, 14, 4, 6, 5, fur)
        self._px3(surf, 19, 6, 3, 3, dark)
        self._px(surf, 17, 5, 1, 1, eye)
        self._px(surf, 17, 6, 1, 1, (20, 15, 10))
        self._px3(surf, 15, 2, 3, 3, dark)
        self._px(surf, 16, 2, 1, 1, _shade(dark, 20))
        self._px3(surf, 2, 7, 3, 2, dark)
        self._px(surf, 1, 6, 2, 2, _shade(dark, -10))
        if idle or step == 0:
            legs = ((5, 12), (9, 12), (13, 12), (16, 12))
        else:
            legs = ((4, 12), (10, 12), (12, 12), (17, 12))
        for lx, ly in legs:
            self._px3(surf, lx, ly, 2, 4, dark, lit=False)
            self._px(surf, lx, ly + 4, 2, 1, (25, 20, 18))
        if self._has("fangs"):
            self._px(surf, 21, 8, 1, 2, (240, 240, 230))
            self._px(surf, 20, 8, 1, 1, (240, 240, 230))
        return surf

    def _draw_shadow(self) -> pygame.Surface:
        surf = self._canvas(18, 26)
        c = self.spec.skin_c
        layers = [(6, 1, 6, 5), (4, 6, 10, 8), (3, 14, 12, 6), (2, 20, 14, 4)]
        for i, (x, y, w, h) in enumerate(layers):
            self._px(surf, x, y, w, h, _shade(c, -10 + i * 8))
        # wisps
        self._px(surf, 1, 18, 2, 5, _shade(c, 20))
        self._px(surf, 15, 17, 2, 6, _shade(c, 15))
        self._px(surf, 7, 4, 1, 1, (200, 40, 40))
        self._px(surf, 11, 4, 1, 1, (200, 40, 40))
        self._px(surf, 8, 6, 3, 1, (120, 20, 30))
        return surf

    def _draw_armor(self, *, idle: bool, step: int) -> pygame.Surface:
        surf = self._canvas(18, 28)
        metal = self.spec.outfit_c
        dark = _shade(metal, -40)
        shine = _shade(metal, 35)
        self._px3(surf, 5, 1, 8, 7, metal)
        self._px(surf, 6, 3, 6, 3, (8, 8, 14))
        self._px(surf, 7, 4, 4, 1, shine)
        # crest
        self._px(surf, 8, 0, 2, 2, (160, 40, 48))
        self._px3(surf, 5, 8, 8, 9, metal)
        self._px(surf, 6, 10, 6, 1, dark)
        self._px(surf, 6, 13, 6, 1, dark)
        self._px3(surf, 3, 9, 2, 6, dark)
        self._px3(surf, 13, 9, 2, 6, dark)
        if idle:
            legs = ((5, 17), (10, 17))
        elif step == 0:
            legs = ((4, 17), (11, 17))
        else:
            legs = ((6, 17), (9, 17))
        for lx, ly in legs:
            self._px3(surf, lx, ly, 3, 8, metal)
            self._px(surf, lx, ly + 8, 3, 2, dark)
        return surf

    def _draw_humanoid(self, *, idle: bool, step: int, child: bool) -> pygame.Surface:
        short = child or self.spec.race_id in {"gnome", "halfling", "goblinoid"} or self._has("small")
        dwarf = self.spec.race_id == "dwarf"
        cls = (self.spec.class_id or "").lower()
        if short:
            gw, gh, head_y, torso_y, leg_y, boot_y = 16, 20, 4, 8, 13, 17
        elif dwarf:
            gw, gh, head_y, torso_y, leg_y, boot_y = 18, 22, 4, 9, 14, 19
        else:
            gw, gh, head_y, torso_y, leg_y, boot_y = 18, 28, 4, 10, 18, 24

        surf = self._canvas(gw + 6, gh + 2)
        ox = 3
        skin = self.spec.skin_c
        hair = self.spec.hair_c
        outfit = self.spec.outfit_c
        pants = _shade(outfit, -30)
        boot = (28, 22, 18)
        outline = (18, 16, 20)
        ghost = self._has("ghost") or self.spec.race_id == "spirit"
        if ghost:
            skin = _shade(skin, 15)
            outfit = _shade(outfit, 20)

        # —— legs ——
        lw = 3 if not short else 2
        if idle:
            legs = ((ox + 5, leg_y), (ox + 9, leg_y))
            boots = ((ox + 5, boot_y), (ox + 9, boot_y))
        elif step == 0:
            legs = ((ox + 4, leg_y), (ox + 10, leg_y))
            boots = ((ox + 3, boot_y), (ox + 11, boot_y))
        else:
            legs = ((ox + 6, leg_y), (ox + 8, leg_y))
            boots = ((ox + 6, boot_y), (ox + 9, boot_y))
        for lx, ly in legs:
            self._px3(surf, lx, ly, lw, boot_y - leg_y, pants)
        for bx, by in boots:
            self._px3(surf, bx, by, lw + 1, 2, boot, lit=False)

        # —— torso / class silhouette ——
        tw = 8 if not short else 6
        th = leg_y - torso_y
        self._px3(surf, ox + 4, torso_y, tw, th, outfit)
        # belt
        self._px(surf, ox + 4, torso_y + th - 2, tw, 1, _shade(outfit, -40))
        self._px(surf, ox + 7, torso_y + th - 2, 2, 1, (180, 150, 60))

        if self._has("dress", "torn_dress", "robe") or cls in {"mage", "cleric", "noble"}:
            skirt = _shade(outfit, -12)
            self._px3(surf, ox + 3, torso_y + th - 3, tw + 2, 5, skirt)
            if self._has("torn_dress"):
                self._px(surf, ox + 4, torso_y + th + 1, 2, 2, (20, 18, 22))
        if self._has("cloak") or cls == "ranger":
            self._px3(surf, ox + 2, torso_y, 2, th + 3, _shade(outfit, -40))
            self._px(surf, ox + 2, torso_y + th + 2, 3, 1, _shade(outfit, -50))
        if self._has("apron") or cls == "bartender":
            self._px3(surf, ox + 5, torso_y + 2, 5, th - 1, (210, 205, 190))
            self._px(surf, ox + 6, torso_y + 4, 3, 1, (160, 40, 50))
        if self._has("muscle") or cls == "barbarian":
            self._px3(surf, ox + 3, torso_y + 1, 2, 5, _shade(skin, -8))
            self._px3(surf, ox + 11, torso_y + 1, 2, 5, _shade(skin, -8))
            # fur waist
            self._px(surf, ox + 4, torso_y + th - 3, tw, 2, (90, 70, 45))
        if cls == "warrior":
            # chest plate
            self._px(surf, ox + 5, torso_y + 1, tw - 2, 3, _shade(outfit, 25))
            self._px(surf, ox + 6, torso_y + 2, 1, 2, _shade(outfit, 40))
        if cls == "rogue":
            self._px(surf, ox + 5, torso_y + 2, tw - 2, 1, _shade(outfit, -45))
            self._px(surf, ox + 5, torso_y + 5, tw - 2, 1, _shade(outfit, -45))

        # front arm
        arm_x = ox + 11 if not short else ox + 9
        self._px3(surf, arm_x, torso_y + 1, 2, 5, skin)
        self._px(surf, arm_x, torso_y + 5, 2, 1, _shade(skin, -20))

        # —— head ——
        hw, hh = (7, 6) if not short else (7, 5)
        hx = ox + 5
        self._px3(surf, hx, head_y, hw, hh, skin)
        # nose hint
        self._px(surf, hx + hw - 1, head_y + 2, 1, 2, _shade(skin, -15))

        if not self._has("bald"):
            self._px3(surf, hx, head_y - 2, hw, 3, hair, lit=False)
            self._px(surf, hx - 1, head_y, 1, 4, hair)
            if not short:
                self._px(surf, hx + hw, head_y + 1, 1, 3, hair)

        if self.spec.race_id == "tiefling" or self._has("horns"):
            horn = (45, 32, 38)
            self._px3(surf, hx, head_y - 4, 2, 4, horn, lit=False)
            self._px3(surf, hx + hw - 2, head_y - 4, 2, 4, horn, lit=False)
            self._px(surf, hx - 1, head_y - 3, 1, 1, horn)
            self._px(surf, hx + hw, head_y - 3, 1, 1, horn)
        if self.spec.race_id in {"elf", "half_elf"} or self._has("ears"):
            self._px(surf, hx + hw, head_y + 1, 3, 2, skin)
            self._px(surf, hx + hw + 2, head_y, 1, 1, skin)
        if self.spec.race_id == "goblinoid":
            self._px(surf, hx - 2, head_y + 1, 2, 2, skin)
            self._px(surf, hx + hw, head_y + 1, 2, 2, skin)
        if self.spec.race_id == "gnome" or self._has("hat") or cls == "mage":
            hat = (55, 40, 90) if cls == "mage" else ((50, 120, 70) if self.spec.race_id == "gnome" else _shade(outfit, 20))
            self._px3(surf, hx - 1, head_y - 2, hw + 2, 2, hat)
            self._px3(surf, hx + 1, head_y - 5, hw - 2, 3, hat)
            if cls == "mage":
                self._px(surf, hx + hw // 2, head_y - 6, 2, 1, (200, 180, 60))
        if cls == "warrior":
            # nasal helm
            self._px3(surf, hx, head_y - 1, hw, 2, _shade(outfit, 10), lit=False)
            self._px(surf, hx + hw // 2, head_y + 1, 1, 3, _shade(outfit, -20))
        if self._has("scarf"):
            self._px3(surf, hx, head_y + hh - 1, hw, 2, (160, 40, 50))
        if self._has("hood") or cls == "rogue":
            hood = _shade(outfit, -25)
            self._px3(surf, hx - 1, head_y - 2, hw + 2, 3, hood, lit=False)
            self._px(surf, hx - 1, head_y + 1, 1, 3, hood)
            self._px(surf, hx + hw, head_y + 1, 1, 3, hood)

        eye = (255, 200, 80) if self.spec.race_id == "tiefling" else outline
        if ghost:
            eye = (200, 230, 255)
        if self.spec.race_id == "undead" or self._has("rot"):
            eye = (80, 200, 90)
        self._px(surf, hx + hw - 2, head_y + 2, 1, 1, eye)
        self._px(surf, hx + hw - 2, head_y + 3, 1, 1, (240, 240, 240))

        if self._has("bite_marks"):
            self._px(surf, hx + 1, head_y + 3, 1, 1, (140, 40, 50))
            self._px(surf, hx + 2, head_y + 4, 1, 1, (140, 40, 50))
        if self._has("rot") or self.spec.race_id == "undead":
            self._px(surf, hx + 1, head_y + 3, 2, 1, _shade(skin, -45))
            self._px(surf, hx + 3, head_y + 4, 1, 1, (40, 60, 40))
        if dwarf or self.spec.race_id == "gnome":
            beard = (210, 200, 180) if dwarf else (180, 160, 120)
            self._px3(surf, hx, head_y + hh, hw - 1, 3, beard, lit=False)
            self._px(surf, hx + 1, head_y + hh + 2, hw - 3, 1, _shade(beard, -20))

        # —— gear (distinct silhouettes) ——
        if self._has("sword", "rapier", "scimitar") or cls == "warrior":
            blade = (210, 210, 220)
            self._px(surf, ox + 14, torso_y - 1, 1, 10, blade)
            self._px(surf, ox + 14, torso_y - 1, 1, 2, (240, 240, 250))
            self._px(surf, ox + 13, torso_y + 8, 3, 1, (90, 70, 40))
            self._px(surf, ox + 14, torso_y + 9, 1, 2, (70, 50, 30))
        if self._has("dagger") or cls == "rogue":
            self._px(surf, ox + 14, torso_y + 2, 1, 5, (200, 200, 210))
            self._px(surf, ox + 13, torso_y + 6, 3, 1, (80, 60, 40))
            self._px(surf, ox + 2, torso_y + 3, 1, 4, (200, 200, 210))
        if self._has("axe") or cls == "barbarian":
            self._px(surf, ox + 14, torso_y, 1, 9, (90, 60, 35))
            self._px3(surf, ox + 13, torso_y, 4, 3, (160, 160, 170))
        if self._has("shield") or cls == "warrior":
            self._px3(surf, ox + 1, torso_y + 1, 4, 6, (85, 95, 115))
            self._px(surf, ox + 2, torso_y + 2, 2, 4, (150, 155, 175))
            self._px(surf, ox + 3, torso_y + 3, 1, 2, (180, 40, 48))
        if self._has("bow") or cls == "ranger":
            self._px(surf, ox + 14, torso_y - 2, 1, 12, (120, 85, 45))
            self._px(surf, ox + 15, torso_y, 1, 8, (180, 170, 140))
            # quiver
            self._px3(surf, ox + 3, torso_y + 2, 2, 5, (90, 60, 40))
            self._px(surf, ox + 3, torso_y + 1, 1, 2, (200, 200, 210))
            self._px(surf, ox + 4, torso_y + 1, 1, 2, (200, 200, 210))
        if self._has("staff") or cls == "mage":
            self._px(surf, ox + 14, head_y, 1, boot_y - head_y + 1, (100, 70, 40))
            self._px3(surf, ox + 13, head_y - 1, 3, 3, (140, 90, 200))
            self._px(surf, ox + 14, head_y, 1, 1, (220, 200, 255))
        if self._has("holy_symbol") or cls == "cleric":
            self._px(surf, ox + 7, torso_y + 2, 3, 3, (210, 180, 70))
            self._px(surf, ox + 8, torso_y + 1, 1, 5, (210, 180, 70))
            self._px(surf, ox + 6, torso_y + 3, 5, 1, (210, 180, 70))
        if self._has("rapier") or cls == "noble":
            self._px(surf, ox + 14, torso_y, 1, 9, (220, 220, 230))
            self._px(surf, ox + 13, torso_y + 1, 3, 1, (180, 150, 60))
        if self._has("mug"):
            self._px3(surf, ox + 13, torso_y + 3, 3, 4, (100, 60, 40))
            self._px(surf, ox + 14, torso_y + 4, 1, 2, (140, 40, 50))
        if self._has("doll"):
            self._px3(surf, ox + 13, torso_y + 4, 3, 5, (140, 90, 70))
            self._px(surf, ox + 14, torso_y + 4, 1, 1, skin)
        if self._has("ribbon"):
            self._px(surf, hx + 1, head_y - 1, 3, 1, (180, 40, 60))
            self._px(surf, hx + 2, head_y, 1, 2, (180, 40, 60))
        if self._has("coin_pouch"):
            self._px3(surf, ox + 4, leg_y - 1, 3, 3, (160, 130, 50))
        if self._has("earrings"):
            self._px(surf, hx + hw, head_y + 3, 1, 2, (220, 180, 60))
        if self._has("cards"):
            self._px3(surf, ox + 13, torso_y + 2, 3, 5, (230, 220, 210))
            self._px(surf, ox + 14, torso_y + 3, 1, 2, (160, 40, 50))
        if self._has("shambling"):
            self._px(surf, ox + 3, torso_y + 2, 2, 3, _shade(skin, -30))
            self._px(surf, ox + 12, torso_y + 4, 2, 2, (50, 70, 40))

        if ghost:
            self._px(surf, ox + 3, boot_y + 1, tw + 2, 1, _shade(outfit, 45))
            self._px(surf, ox + 2, boot_y + 2, tw + 4, 1, _shade(outfit, 25))

        return surf


@lru_cache(maxsize=128)
def get_sprite(
    race_id: str = "human",
    class_id: str = "warrior",
    scale: int = 3,
    features: tuple[str, ...] = (),
    skin: tuple[int, int, int] | None = None,
    hair: tuple[int, int, int] | None = None,
    outfit: tuple[int, int, int] | None = None,
) -> CharacterSprite:
    return CharacterSprite(
        SpriteSpec(
            race_id=race_id or "human",
            class_id=class_id or "warrior",
            skin=skin,
            hair=hair,
            outfit=outfit,
            features=features,
            scale=scale,
        )
    )


@lru_cache(maxsize=64)
def get_sprite_for_character(character_id: str, scale: int = 3) -> CharacterSprite | None:
    spec = spec_from_character_id(character_id, scale=scale)
    if spec is None:
        return None
    return CharacterSprite(spec)


def get_sprite_for_visual(
    visual_id: str,
    *,
    scale: int = 2,
    fallback_team_player: bool = False,
) -> CharacterSprite | None:
    """
    Resolve combat ``visual_id`` to a sprite.

    Supports cast ids from ``characters.json`` and ``pc:race:class`` tokens
    produced by the campaign combat bridge for player sheets.
    """
    vid = (visual_id or "").strip()
    if not vid:
        if fallback_team_player:
            return get_sprite("human", "warrior", scale, features=features_for_class("warrior"))
        return None
    pc = parse_pc_visual(vid)
    if pc is not None:
        race_id, class_id = pc
        return get_sprite(race_id, class_id, scale, features=features_for_class(class_id))
    spr = get_sprite_for_character(vid, scale=scale)
    if spr is not None:
        return spr
    if fallback_team_player:
        return get_sprite("human", "warrior", scale, features=features_for_class("warrior"))
    return None


def blit_character(
    surface: pygame.Surface,
    character_id: str,
    dest: tuple[int, int],
    *,
    scale: int = 2,
    facing_right: bool = True,
    anchor: str = "midbottom",
) -> bool:
    """Draw cast member / pc: visual at dest. Returns False if unknown id."""
    spr = get_sprite_for_visual(character_id, scale=scale)
    if spr is None:
        return False
    frame = spr.frame(facing_right=facing_right, moving=False, phase=0.0)
    if anchor == "midbottom":
        rect = frame.get_rect(midbottom=dest)
    elif anchor == "center":
        rect = frame.get_rect(center=dest)
    else:
        rect = frame.get_rect(topleft=dest)
    surface.blit(frame, rect)
    return True
