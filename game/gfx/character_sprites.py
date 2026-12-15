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
        surf = self._canvas(14, 24)
        wood = self.spec.outfit_c
        bristle = _shade(self.spec.hair_c, 20)
        self._px(surf, 6, 2, 2, 14, wood)
        self._px(surf, 3, 15, 8, 3, bristle)
        self._px(surf, 2, 18, 10, 3, bristle)
        self._px(surf, 4, 21, 6, 2, _shade(bristle, -20))
        return surf

    def _draw_wolf(self, *, idle: bool, step: int) -> pygame.Surface:
        surf = self._canvas(22, 16)
        fur = self.spec.skin_c
        dark = _shade(fur, -30)
        eye = (220, 200, 80)
        # body
        self._px(surf, 4, 6, 12, 5, fur)
        self._px(surf, 14, 5, 5, 4, fur)  # head
        self._px(surf, 18, 6, 2, 2, dark)  # snout
        self._px(surf, 16, 6, 1, 1, eye)
        self._px(surf, 15, 3, 2, 2, dark)  # ear
        self._px(surf, 3, 7, 2, 2, dark)  # tail tip
        # legs
        if idle or step == 0:
            self._px(surf, 5, 11, 2, 4, dark)
            self._px(surf, 8, 11, 2, 4, dark)
            self._px(surf, 12, 11, 2, 4, dark)
            self._px(surf, 15, 11, 2, 4, dark)
        else:
            self._px(surf, 4, 11, 2, 4, dark)
            self._px(surf, 9, 11, 2, 4, dark)
            self._px(surf, 11, 11, 2, 4, dark)
            self._px(surf, 16, 11, 2, 4, dark)
        if self._has("fangs"):
            self._px(surf, 19, 7, 1, 2, (240, 240, 230))
        return surf

    def _draw_shadow(self) -> pygame.Surface:
        surf = self._canvas(16, 24)
        c = self.spec.skin_c
        for i, (x, y, w, h) in enumerate(
            [(5, 2, 6, 5), (4, 7, 8, 8), (3, 15, 10, 6), (2, 20, 12, 3)]
        ):
            self._px(surf, x, y, w, h, _shade(c, i * 5))
        self._px(surf, 7, 5, 1, 1, (180, 40, 40))
        self._px(surf, 10, 5, 1, 1, (180, 40, 40))
        return surf

    def _draw_armor(self, *, idle: bool, step: int) -> pygame.Surface:
        surf = self._canvas(16, 26)
        metal = self.spec.outfit_c
        dark = _shade(metal, -40)
        # empty helm
        self._px(surf, 5, 2, 7, 6, metal)
        self._px(surf, 6, 4, 5, 2, (10, 10, 15))
        self._px(surf, 5, 8, 7, 8, metal)
        self._px(surf, 4, 9, 2, 5, dark)  # arms
        self._px(surf, 11, 9, 2, 5, dark)
        if idle:
            self._px(surf, 5, 16, 3, 7, metal)
            self._px(surf, 9, 16, 3, 7, metal)
        elif step == 0:
            self._px(surf, 4, 16, 3, 7, metal)
            self._px(surf, 10, 16, 3, 7, metal)
        else:
            self._px(surf, 6, 16, 3, 7, metal)
            self._px(surf, 8, 16, 3, 7, metal)
        self._px(surf, 5, 23, 3, 2, dark)
        self._px(surf, 9, 23, 3, 2, dark)
        return surf

    def _draw_humanoid(self, *, idle: bool, step: int, child: bool) -> pygame.Surface:
        short = child or self.spec.race_id in {"gnome", "halfling", "goblinoid"} or self._has("small")
        dwarf = self.spec.race_id == "dwarf"
        if short:
            gw, gh, head_y, torso_y, leg_y, boot_y = 14, 18, 3, 7, 11, 15
        elif dwarf:
            gw, gh, head_y, torso_y, leg_y, boot_y = 16, 20, 3, 8, 13, 17
        else:
            gw, gh, head_y, torso_y, leg_y, boot_y = 16, 24, 3, 9, 16, 21

        surf = self._canvas(gw + 4, gh + 2)
        ox = 2
        skin = self.spec.skin_c
        hair = self.spec.hair_c
        outfit = self.spec.outfit_c
        pants = _shade(outfit, -25)
        boot = (30, 25, 20)
        outline = (20, 18, 22)
        ghost = self._has("ghost") or self.spec.race_id == "spirit"
        if ghost:
            skin = _shade(skin, 15)
            outfit = _shade(outfit, 20)

        # legs
        lw = 3 if not short else 2
        if idle:
            self._px(surf, ox + 5, leg_y, lw, boot_y - leg_y, pants)
            self._px(surf, ox + 8, leg_y, lw, boot_y - leg_y, pants)
            self._px(surf, ox + 5, boot_y, lw, 2, boot)
            self._px(surf, ox + 8, boot_y, lw, 2, boot)
        elif step == 0:
            self._px(surf, ox + 4, leg_y, lw, boot_y - leg_y, pants)
            self._px(surf, ox + 9, leg_y, lw, boot_y - leg_y, pants)
            self._px(surf, ox + 3, boot_y, lw, 2, boot)
            self._px(surf, ox + 10, boot_y, lw, 2, boot)
        else:
            self._px(surf, ox + 6, leg_y, lw, boot_y - leg_y, pants)
            self._px(surf, ox + 7, leg_y, lw, boot_y - leg_y, pants)
            self._px(surf, ox + 6, boot_y, lw, 2, boot)
            self._px(surf, ox + 8, boot_y, lw, 2, boot)

        # torso
        tw = 7 if not short else 6
        th = leg_y - torso_y
        self._px(surf, ox + 4, torso_y, tw, th, outfit)
        if self._has("dress", "torn_dress", "robe"):
            self._px(surf, ox + 3, torso_y + th - 2, tw + 2, 4, _shade(outfit, -10))
        if self._has("cloak"):
            self._px(surf, ox + 3, torso_y, 2, th + 2, _shade(outfit, -35))
        if self._has("apron"):
            self._px(surf, ox + 5, torso_y + 2, 4, th - 1, (200, 195, 180))
        if self._has("muscle"):
            self._px(surf, ox + 3, torso_y + 1, 2, 4, _shade(skin, -10))
            self._px(surf, ox + 10, torso_y + 1, 2, 4, _shade(skin, -10))

        # arm
        self._px(surf, ox + 10 if not short else ox + 9, torso_y + 1, 2, 4, skin)

        # head
        hw, hh = (6, 5) if not short else (7, 5)
        hx = ox + 5
        self._px(surf, hx, head_y, hw, hh, skin)
        if not self._has("bald"):
            self._px(surf, hx, head_y - 1, hw, 2, hair)
            self._px(surf, hx - 1, head_y, 1, 3, hair)
        if self.spec.race_id == "tiefling" or self._has("horns"):
            horn = (40, 30, 35)
            self._px(surf, hx, head_y - 3, 2, 3, horn)
            self._px(surf, hx + hw - 2, head_y - 3, 2, 3, horn)
        if self.spec.race_id in {"elf", "half_elf"} or self._has("ears"):
            self._px(surf, hx + hw, head_y + 1, 2, 2, skin)
        if self.spec.race_id == "goblinoid" or self._has("ears"):
            self._px(surf, hx - 1, head_y + 1, 2, 2, skin)
            self._px(surf, hx + hw, head_y + 1, 2, 2, skin)
        if self.spec.race_id == "gnome" or self._has("hat"):
            hat = (50, 120, 70) if self.spec.race_id == "gnome" else _shade(outfit, 20)
            self._px(surf, hx, head_y - 2, hw, 2, hat)
            self._px(surf, hx + 1, head_y - 3, hw - 2, 1, hat)
        if self._has("scarf"):
            self._px(surf, hx, head_y + hh - 1, hw, 2, (160, 40, 50))
        if self._has("hood"):
            self._px(surf, hx - 1, head_y - 1, hw + 2, 3, _shade(outfit, -20))
        # eye
        eye = (255, 200, 80) if self.spec.race_id == "tiefling" else outline
        if ghost:
            eye = (200, 230, 255)
        self._px(surf, hx + hw - 2, head_y + 2, 1, 1, eye)
        if self._has("bite_marks"):
            self._px(surf, hx + 1, head_y + 3, 1, 1, (140, 40, 50))
            self._px(surf, hx + 2, head_y + 4, 1, 1, (140, 40, 50))
        if self._has("rot") or self.spec.race_id == "undead":
            self._px(surf, hx + 1, head_y + 3, 2, 1, _shade(skin, -40))
        if dwarf or self.spec.race_id == "gnome":
            self._px(surf, hx, head_y + hh, hw - 1, 2, (210, 200, 180))

        # gear
        if self._has("sword", "rapier", "scimitar", "dagger", "club", "axe", "spear"):
            blade = (200, 200, 210)
            self._px(surf, ox + 12, torso_y, 1, 8, blade)
            self._px(surf, ox + 11, torso_y + 7, 3, 1, (90, 70, 40))
        if self._has("shield"):
            self._px(surf, ox + 2, torso_y + 1, 3, 5, (90, 100, 120))
            self._px(surf, ox + 3, torso_y + 2, 1, 3, (160, 160, 180))
        if self._has("bow"):
            self._px(surf, ox + 12, torso_y - 1, 1, 9, (120, 90, 50))
        if self._has("staff"):
            self._px(surf, ox + 12, head_y, 1, boot_y - head_y + 1, (100, 70, 40))
            self._px(surf, ox + 11, head_y, 3, 2, (120, 80, 180))
        if self._has("holy_symbol"):
            self._px(surf, ox + 6, torso_y + 2, 3, 3, (200, 170, 60))
            self._px(surf, ox + 7, torso_y + 1, 1, 5, (200, 170, 60))
        if self._has("mug"):
            self._px(surf, ox + 11, torso_y + 3, 3, 3, (100, 60, 40))
        if self._has("doll"):
            self._px(surf, ox + 11, torso_y + 4, 3, 4, (120, 80, 60))
        if self._has("ribbon"):
            self._px(surf, hx + 1, head_y - 1, 2, 1, (180, 40, 60))
        if self._has("coin_pouch"):
            self._px(surf, ox + 4, leg_y - 1, 3, 2, (160, 130, 50))
        if self._has("earrings"):
            self._px(surf, hx + hw, head_y + 3, 1, 1, (220, 180, 60))
        if self._has("cards"):
            self._px(surf, ox + 11, torso_y + 2, 3, 4, (220, 210, 200))
        if self._has("shambling"):
            self._px(surf, ox + 3, torso_y + 2, 2, 2, _shade(skin, -25))

        if ghost:
            # translucency hint — lighter outline fringe
            self._px(surf, ox + 3, boot_y + 1, tw + 2, 1, _shade(outfit, 40))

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
