"""
Procedural 24×24 indie pixel characters (race / class / features).

Idle (4) · Walk (4) · Attack (3) · Hurt (2) banks, nearest-neighbour scaled.
No external art files — pure pygame + game.gfx.pixel_art.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import pygame

from game.gameplay.characters_catalog import try_get_character
from game.gfx import pixel_art as pa


Color = tuple[int, int, int]

GRID = 24  # base art resolution before scale


# Default class outfit accents when appearance omits outfit
_CLASS_OUTFIT: dict[str, Color] = {
    "mage": pa.PALETTE["indigo"],
    "warrior": pa.PALETTE["steel"],
    "rogue": pa.PALETTE["moss"],
    "cleric": pa.PALETTE["bone"],
    "barbarian": pa.PALETTE["wood_lit"],
    "ranger": pa.PALETTE["moss_lit"],
    "noble": pa.PALETTE["wine"],
    "merchant": pa.PALETTE["plank"],
    "commoner": pa.PALETTE["cobble"],
    "bartender": pa.PALETTE["wood"],
    "strongman": pa.PALETTE["slate_mid"],
    "child": (130, 100, 120),
    "monster": pa.PALETTE["slate"],
}

_RACE_SKIN: dict[str, Color] = {
    "human": pa.PALETTE["skin"],
    "tiefling": (168, 62, 72),
    "gnome": (230, 190, 150),
    "elf": (230, 200, 175),
    "dwarf": (200, 150, 110),
    "half_elf": (225, 190, 160),
    "halfling": (225, 185, 145),
    "vistani": (185, 140, 110),
    "undead": (110, 130, 100),
    "construct": pa.PALETTE["metal"],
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
        return self.skin or _RACE_SKIN.get(self.race_id, pa.PALETTE["skin"])

    @property
    def hair_c(self) -> Color:
        return self.hair or pa.PALETTE["hair"]

    @property
    def outfit_c(self) -> Color:
        return self.outfit or _CLASS_OUTFIT.get(self.class_id, pa.PALETTE["steel"])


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
    return f"pc:{(race_id or 'human').strip()}:{(class_id or 'warrior').strip()}"


def parse_pc_visual(visual_id: str) -> tuple[str, str] | None:
    raw = (visual_id or "").strip()
    if not raw.startswith("pc:"):
        return None
    parts = raw.split(":")
    if len(parts) < 3:
        return None
    return parts[1] or "human", parts[2] or "warrior"


def spec_from_sheet(sheet, *, scale: int = 3) -> SpriteSpec:
    return SpriteSpec(
        race_id=sheet.race_id or "human",
        class_id=sheet.class_id or "warrior",
        outfit=tuple(sheet.color) if sheet.color else None,  # type: ignore[arg-type]
        features=features_for_class(sheet.class_id),
        scale=scale,
    )


class CharacterSprite:
    """Cached animation banks facing right; flip for left."""

    def __init__(self, spec: SpriteSpec) -> None:
        self.spec = spec
        self._idle = [self._finish(self._draw(pose="idle", frame=i)) for i in range(4)]
        self._walk = [self._finish(self._draw(pose="walk", frame=i)) for i in range(4)]
        self._attack = [self._finish(self._draw(pose="attack", frame=i)) for i in range(3)]
        self._hurt = [
            self._finish(self._draw(pose="hurt", frame=0)),
            self._finish(pa.flash_tint(self._draw(pose="hurt", frame=1), (255, 80, 80), 0.7)),
        ]
        self._idle_l = [pygame.transform.flip(f, True, False) for f in self._idle]
        self._walk_l = [pygame.transform.flip(f, True, False) for f in self._walk]
        self._attack_l = [pygame.transform.flip(f, True, False) for f in self._attack]
        self._hurt_l = [pygame.transform.flip(f, True, False) for f in self._hurt]
        self._portrait = self._build_portrait()
        self.width = self._idle[0].get_width()
        self.height = self._idle[0].get_height()

    def _finish(self, raw: pygame.Surface) -> pygame.Surface:
        art = pa.finish_sprite(raw, outline=True, shadow=True, highlight=True)
        return pa.scale_surface(art, max(1, self.spec.scale))

    def _build_portrait(self) -> pygame.Surface:
        # Bust from idle frame 0 before scale — re-draw head crop at 32
        bust_src = self._draw(pose="idle", frame=0)
        # crop upper body
        head = pa.canvas(16, 16)
        head.blit(bust_src, (-4, 0))
        finished = pa.finish_sprite(head, outline=True, shadow=False, highlight=True)
        scaled = pa.scale_surface(finished, 2)  # 32-ish
        return pa.portrait_frame(scaled, size=32)

    def frame(
        self,
        *,
        facing_right: bool = True,
        moving: bool = False,
        phase: float = 0.0,
        pose: str | None = None,
    ) -> pygame.Surface:
        p = (pose or ("walk" if moving else "idle")).lower()
        if p == "hurt":
            bank = self._hurt if facing_right else self._hurt_l
            idx = min(len(bank) - 1, int(phase * len(bank)))
            return bank[idx]
        if p == "attack":
            bank = self._attack if facing_right else self._attack_l
            idx = min(len(bank) - 1, int(phase * len(bank)))
            return bank[idx]
        if p == "walk" or moving:
            bank = self._walk if facing_right else self._walk_l
            idx = int(phase * len(bank)) % len(bank)
            return bank[idx]
        bank = self._idle if facing_right else self._idle_l
        idx = int(phase * len(bank)) % len(bank)
        return bank[idx]

    def portrait(self) -> pygame.Surface:
        return self._portrait

    def _has(self, *names: str) -> bool:
        feats = set(self.spec.features)
        return any(n in feats for n in names)

    def _draw(self, *, pose: str, frame: int) -> pygame.Surface:
        race = self.spec.race_id
        if self._has("broom") or (race == "construct" and self._has("broom")):
            return self._draw_broom(pose=pose, frame=frame)
        if self._has("quadruped") or race == "beast":
            return self._draw_wolf(pose=pose, frame=frame)
        if self._has("shadow_form"):
            return self._draw_shadow(pose=pose, frame=frame)
        if self._has("armor_shell") or (race == "construct" and self._has("empty_helm")):
            return self._draw_armor(pose=pose, frame=frame)
        child = self._has("child") or self.spec.class_id == "child"
        return self._draw_humanoid(pose=pose, frame=frame, child=child)

    # —— special forms ——
    def _draw_broom(self, *, pose: str, frame: int) -> pygame.Surface:
        surf = pa.canvas(GRID, GRID)
        wood = self.spec.outfit_c
        bristle = pa.shade(self.spec.hair_c, 20)
        bob = (0, -1, 0, 1)[frame % 4] if pose == "idle" else 0
        lean = 0
        if pose == "attack":
            lean = (-2, 2, 0)[min(frame, 2)]
        if pose == "walk":
            lean = (-1, 0, 1, 0)[frame % 4]
        pa.fill_rect_shaded(surf, 11 + lean, 2 + bob, 2, 12, wood)
        pa.fill_rect(surf, 7 + lean, 13 + bob, 10, 3, bristle)
        pa.fill_rect(surf, 6 + lean, 16 + bob, 12, 3, pa.shade(bristle, -15))
        for i in range(6):
            pa.put(surf, 7 + lean + i * 2, 19 + bob, pa.shade(bristle, -25))
        return surf

    def _draw_wolf(self, *, pose: str, frame: int) -> pygame.Surface:
        surf = pa.canvas(GRID, GRID)
        fur = self.spec.skin_c
        dark = pa.shade(fur, -28)
        bob = (0, -1, 0, 1)[frame % 4] if pose == "idle" else 0
        leg_off = 0
        if pose == "walk":
            leg_off = (-1, 0, 1, 0)[frame % 4]
        if pose == "attack":
            bob = -1
        pa.fill_rect_shaded(surf, 4, 10 + bob, 12, 5, fur)
        pa.fill_rect(surf, 6, 13 + bob, 8, 2, pa.shade(fur, 18))
        pa.fill_rect_shaded(surf, 14, 8 + bob, 6, 5, fur)
        pa.fill_rect(surf, 19, 10 + bob, 3, 3, dark)
        pa.put(surf, 17, 9 + bob, (220, 200, 80))
        pa.fill_rect(surf, 15, 6 + bob, 3, 3, dark)
        for lx in (5, 9, 13, 16):
            pa.fill_rect(surf, lx + leg_off, 15 + bob, 2, 4, dark)
        if self._has("fangs"):
            pa.put(surf, 21, 12 + bob, pa.PALETTE["bone"])
        return surf

    def _draw_shadow(self, *, pose: str, frame: int) -> pygame.Surface:
        surf = pa.canvas(GRID, GRID)
        c = self.spec.skin_c
        drift = (0, 1, 0, -1)[frame % 4]
        layers = [(7, 3, 6, 5), (5, 8, 10, 7), (4, 15, 12, 5), (3, 20, 14, 3)]
        for i, (x, y, w, h) in enumerate(layers):
            pa.fill_rect(surf, x + drift, y, w, h, pa.shade(c, -8 + i * 6))
        pa.put(surf, 9 + drift, 5, (200, 40, 40))
        pa.put(surf, 12 + drift, 5, (200, 40, 40))
        return surf

    def _draw_armor(self, *, pose: str, frame: int) -> pygame.Surface:
        surf = pa.canvas(GRID, GRID)
        metal = self.spec.outfit_c
        dark = pa.shade(metal, -40)
        bob = (0, -1, 0, 1)[frame % 4] if pose == "idle" else 0
        swing = 0
        if pose == "attack":
            swing = (-2, 3, 1)[min(frame, 2)]
        if pose == "walk":
            swing = (-1, 0, 1, 0)[frame % 4]
        pa.fill_rect_shaded(surf, 8, 2 + bob, 8, 6, metal)
        pa.fill_rect(surf, 9, 4 + bob, 6, 2, (8, 8, 14))
        pa.fill_rect(surf, 11, 1 + bob, 2, 2, pa.PALETTE["wine"])
        pa.fill_rect_shaded(surf, 8, 8 + bob, 8, 8, metal)
        pa.fill_rect(surf, 6 + swing, 9 + bob, 2, 5, dark)
        pa.fill_rect(surf, 16, 9 + bob, 2, 5, dark)
        pa.fill_rect_shaded(surf, 8 + swing, 16 + bob, 3, 6, metal)
        pa.fill_rect_shaded(surf, 13 - swing, 16 + bob, 3, 6, metal)
        return surf

    def _draw_humanoid(self, *, pose: str, frame: int, child: bool) -> pygame.Surface:
        short = child or self.spec.race_id in {"gnome", "halfling", "goblinoid"} or self._has("small")
        dwarf = self.spec.race_id == "dwarf"
        cls = (self.spec.class_id or "").lower()
        # Shorter canvas so gnome/halfling sprites read smaller than adult races.
        gh = 18 if short else (21 if dwarf else GRID)
        surf = pa.canvas(GRID, gh)

        skin = self.spec.skin_c
        hair = self.spec.hair_c
        outfit = self.spec.outfit_c
        pants = pa.shade(outfit, -28)
        boot = pa.PALETTE["wood_deep"]
        ghost = self._has("ghost") or self.spec.race_id == "spirit"
        if ghost:
            skin = pa.shade(skin, 15)
            outfit = pa.shade(outfit, 20)

        # animation offsets
        breath = 0
        leg_l = leg_r = 0
        arm_swing = 0
        weapon_x = 0
        weapon_y = 0
        body_x = 0
        if pose == "idle":
            breath = (0, -1, 0, -1)[frame % 4]
        elif pose == "walk":
            # cycle: L forward, mid, R forward, mid
            cycle = frame % 4
            leg_l = (-1, 0, 1, 0)[cycle]
            leg_r = (1, 0, -1, 0)[cycle]
            arm_swing = (-1, 0, 1, 0)[cycle]
            breath = (0, -1, 0, 0)[cycle]
        elif pose == "attack":
            # wind-up, strike, recover
            arm_swing = (-2, 4, 1)[min(frame, 2)]
            weapon_x = (-1, 3, 1)[min(frame, 2)]
            weapon_y = (1, -2, 0)[min(frame, 2)]
            body_x = (0, 1, 0)[min(frame, 2)]
        elif pose == "hurt":
            body_x = -1
            breath = 1

        # proportions in 24 grid
        if short:
            hx, hy, hw, hh = 8, 4 + breath, 7, 5
            tx, ty, tw, th = 8, 9 + breath, 7, 6
            ly = 15 + breath
        elif dwarf:
            hx, hy, hw, hh = 8, 4 + breath, 8, 5
            tx, ty, tw, th = 8, 9 + breath, 8, 6
            ly = 15 + breath
        else:
            hx, hy, hw, hh = 8, 3 + breath, 7, 6
            tx, ty, tw, th = 8, 9 + breath, 8, 7
            ly = 16 + breath

        hx += body_x
        tx += body_x

        # legs
        pa.fill_rect_shaded(surf, tx + 1 + leg_l, ly, 3, 5, pants)
        pa.fill_rect_shaded(surf, tx + 4 + leg_r, ly, 3, 5, pants)
        pa.fill_rect(surf, tx + 1 + leg_l, ly + 5, 3, 2, boot)
        pa.fill_rect(surf, tx + 4 + leg_r, ly + 5, 3, 2, boot)

        # torso
        pa.fill_rect_shaded(surf, tx, ty, tw, th, outfit)
        pa.fill_rect(surf, tx, ty + th - 1, tw, 1, pa.shade(outfit, -40))
        pa.put(surf, tx + tw // 2, ty + th - 1, pa.PALETTE["gold"])

        if self._has("dress", "torn_dress", "robe") or cls in {"mage", "cleric", "noble"}:
            pa.fill_rect_shaded(surf, tx - 1, ty + th - 2, tw + 2, 5, pa.shade(outfit, -10))
        if self._has("cloak") or cls == "ranger":
            cloak_sway = arm_swing if pose == "walk" else breath
            pa.fill_rect_shaded(surf, tx - 2 + cloak_sway, ty, 2, th + 3, pa.shade(outfit, -40))
        if self._has("apron") or cls == "bartender":
            pa.fill_rect_shaded(surf, tx + 1, ty + 2, tw - 2, th - 1, pa.PALETTE["bone"])
        if self._has("muscle") or cls == "barbarian":
            pa.fill_rect_shaded(surf, tx - 1, ty + 1, 2, 4, pa.shade(skin, -8))
            pa.fill_rect_shaded(surf, tx + tw - 1, ty + 1, 2, 4, pa.shade(skin, -8))
            pa.fill_rect(surf, tx, ty + th - 2, tw, 2, pa.PALETTE["wood"])
        if cls == "warrior":
            pa.fill_rect(surf, tx + 1, ty + 1, tw - 2, 3, pa.shade(outfit, 25))
        if cls == "rogue":
            pa.fill_rect(surf, tx + 1, ty + 2, tw - 2, 1, pa.shade(outfit, -45))
            pa.fill_rect(surf, tx + 1, ty + 5, tw - 2, 1, pa.shade(outfit, -45))

        # arm
        arm_x = tx + tw - 1 + arm_swing
        pa.fill_rect_shaded(surf, arm_x, ty + 1, 2, 5, skin)

        # head
        pa.fill_rect_shaded(surf, hx, hy, hw, hh, skin)
        if not self._has("bald"):
            pa.fill_rect(surf, hx, hy - 2, hw, 3, hair)
            pa.fill_rect(surf, hx - 1, hy, 1, 3, hair)

        if self.spec.race_id == "tiefling" or self._has("horns"):
            horn = (45, 32, 38)
            pa.fill_rect(surf, hx, hy - 4, 2, 3, horn)
            pa.fill_rect(surf, hx + hw - 2, hy - 4, 2, 3, horn)
        if self.spec.race_id in {"elf", "half_elf"} or self._has("ears"):
            pa.fill_rect(surf, hx + hw, hy + 1, 3, 2, skin)
        if self.spec.race_id == "goblinoid":
            pa.fill_rect(surf, hx - 2, hy + 1, 2, 2, skin)
            pa.fill_rect(surf, hx + hw, hy + 1, 2, 2, skin)
        if self.spec.race_id == "gnome" or self._has("hat") or cls == "mage":
            hat = pa.PALETTE["indigo"] if cls == "mage" else (
                (50, 120, 70) if self.spec.race_id == "gnome" else pa.shade(outfit, 20)
            )
            pa.fill_rect_shaded(surf, hx - 1, hy - 2, hw + 2, 2, hat)
            pa.fill_rect_shaded(surf, hx + 1, hy - 5, hw - 2, 3, hat)
            if cls == "mage":
                pa.put(surf, hx + hw // 2, hy - 6, pa.PALETTE["gold"])
        if cls == "warrior":
            pa.fill_rect(surf, hx, hy - 1, hw, 2, pa.shade(outfit, 10))
            pa.fill_rect(surf, hx + hw // 2, hy + 1, 1, 3, pa.shade(outfit, -20))
        if self._has("scarf"):
            pa.fill_rect(surf, hx, hy + hh - 1, hw, 2, pa.PALETTE["wine"])
        if self._has("hood") or cls == "rogue":
            hood = pa.shade(outfit, -25)
            pa.fill_rect(surf, hx - 1, hy - 2, hw + 2, 3, hood)
            pa.fill_rect(surf, hx - 1, hy + 1, 1, 3, hood)
            pa.fill_rect(surf, hx + hw, hy + 1, 1, 3, hood)

        eye = (255, 200, 80) if self.spec.race_id == "tiefling" else pa.PALETTE["outline"]
        if ghost:
            eye = (200, 230, 255)
        if self.spec.race_id == "undead" or self._has("rot"):
            eye = (80, 200, 90)
        pa.put(surf, hx + hw - 2, hy + 2, eye)
        pa.put(surf, hx + hw - 2, hy + 3, (240, 240, 240))

        if self._has("bite_marks"):
            pa.put(surf, hx + 1, hy + 3, pa.PALETTE["wine"])
            pa.put(surf, hx + 2, hy + 4, pa.PALETTE["wine"])
        if self._has("rot") or self.spec.race_id == "undead":
            pa.fill_rect(surf, hx + 1, hy + 3, 2, 1, pa.shade(skin, -45))
        if dwarf or self.spec.race_id == "gnome":
            beard = (210, 200, 180) if dwarf else (180, 160, 120)
            pa.fill_rect(surf, hx, hy + hh, hw - 1, 3, beard)

        # gear
        wx = tx + tw + weapon_x
        wy = ty + weapon_y
        if self._has("sword", "rapier", "scimitar") or cls == "warrior":
            pa.fill_rect(surf, wx, wy - 1, 1, 10, pa.PALETTE["metal_lit"])
            pa.fill_rect(surf, wx - 1, wy + 7, 3, 1, pa.PALETTE["wood"])
        if self._has("dagger") or cls == "rogue":
            pa.fill_rect(surf, wx, wy + 2, 1, 5, pa.PALETTE["metal_lit"])
            pa.fill_rect(surf, tx - 1, ty + 3, 1, 4, pa.PALETTE["metal_lit"])
        if self._has("axe") or cls == "barbarian":
            pa.fill_rect(surf, wx, wy, 1, 9, pa.PALETTE["wood"])
            pa.fill_rect_shaded(surf, wx - 1, wy, 4, 3, pa.PALETTE["metal"])
        if self._has("shield") or cls == "warrior":
            pa.fill_rect_shaded(surf, tx - 3, ty + 1, 3, 6, pa.PALETTE["steel"])
            pa.put(surf, tx - 2, ty + 3, pa.PALETTE["wine"])
        if self._has("bow") or cls == "ranger":
            pa.fill_rect(surf, wx, wy - 2, 1, 12, pa.PALETTE["wood_lit"])
            pa.fill_rect(surf, wx + 1, wy, 1, 8, pa.PALETTE["bone"])
            pa.fill_rect_shaded(surf, tx - 2, ty + 2, 2, 5, pa.PALETTE["wood"])
        if self._has("staff") or cls == "mage":
            pa.fill_rect(surf, wx, hy, 1, ly + 6 - hy, pa.PALETTE["wood"])
            pa.fill_rect_shaded(surf, wx - 1, hy - 1, 3, 3, (140, 90, 200))
            pa.put(surf, wx, hy, pa.PALETTE["spark"])
        if self._has("holy_symbol") or cls == "cleric":
            pa.fill_rect(surf, tx + 2, ty + 2, 3, 3, pa.PALETTE["gold"])
            pa.fill_rect(surf, tx + 3, ty + 1, 1, 5, pa.PALETTE["gold"])
        if self._has("rapier") or cls == "noble":
            pa.fill_rect(surf, wx, wy, 1, 9, pa.PALETTE["metal_lit"])
            pa.fill_rect(surf, wx - 1, wy + 1, 3, 1, pa.PALETTE["gold"])
        if self._has("mug"):
            pa.fill_rect_shaded(surf, wx - 1, ty + 3, 3, 4, pa.PALETTE["wood"])
            pa.fill_rect(surf, wx, ty + 4, 1, 2, pa.PALETTE["wine"])
        if self._has("doll"):
            pa.fill_rect_shaded(surf, wx - 1, ty + 4, 3, 5, (140, 90, 70))
        if self._has("ribbon"):
            pa.fill_rect(surf, hx + 1, hy - 1, 3, 1, pa.PALETTE["rose"])
        if self._has("coin_pouch"):
            pa.fill_rect_shaded(surf, tx, ly - 1, 3, 3, pa.PALETTE["gold"])
        if self._has("earrings"):
            pa.put(surf, hx + hw, hy + 3, pa.PALETTE["gold"])
        if self._has("cards"):
            pa.fill_rect_shaded(surf, wx - 1, ty + 2, 3, 5, pa.PALETTE["bone"])
            pa.put(surf, wx, ty + 3, pa.PALETTE["wine"])
        if self._has("shambling"):
            pa.fill_rect(surf, tx - 1, ty + 2, 2, 3, pa.shade(skin, -30))

        if ghost:
            pa.fill_rect(surf, tx - 1, ly + 6, tw + 2, 1, pa.shade(outfit, 40))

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
    moving: bool = False,
    phase: float = 0.0,
    pose: str | None = None,
) -> bool:
    """Draw cast member / pc: visual at dest. Returns False if unknown id."""
    spr = get_sprite_for_visual(character_id, scale=scale)
    if spr is None:
        return False
    frame = spr.frame(
        facing_right=facing_right,
        moving=moving,
        phase=phase,
        pose=pose,
    )
    if anchor == "midbottom":
        rect = frame.get_rect(midbottom=dest)
    elif anchor == "center":
        rect = frame.get_rect(center=dest)
    else:
        rect = frame.get_rect(topleft=dest)
    surface.blit(frame, rect)
    return True
