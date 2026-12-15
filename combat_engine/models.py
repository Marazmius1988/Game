"""Combat entities, stats, conditions, and actions (D&D 5e SRD MVP)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable
from uuid import uuid4


class Ability(Enum):
    STR = "str"
    DEX = "dex"
    CON = "con"
    INT = "int"
    WIS = "wis"
    CHA = "cha"


class Condition(Enum):
    """Subset of SRD conditions relevant to MVP combat math."""

    POISONED = "poisoned"  # disadvantage on attack rolls
    STUNNED = "stunned"  # skip turn (incapacitated stand-in)
    PRONE = "prone"  # disadvantage on attacks; melee vs prone has advantage (simplified)
    INCAPACITATED = "incapacitated"  # cannot take actions
    UNCONSCIOUS = "unconscious"  # 0 HP death saves (heroes); cannot act
    DODGING = "dodging"  # attacks against this creature have disadvantage


class ActionType(Enum):
    ACTION = "action"
    BONUS_ACTION = "bonus_action"


class DamageType(Enum):
    BLUDGEONING = "bludgeoning"
    PIERCING = "piercing"
    SLASHING = "slashing"
    FIRE = "fire"
    COLD = "cold"
    POISON = "poison"
    NECROTIC = "necrotic"
    PSYCHIC = "psychic"
    FORCE = "force"
    THUNDER = "thunder"
    NONE = "none"


@dataclass
class Stats:
    """Six ability scores with SRD modifiers: (score - 10) // 2."""

    strength: int = 10
    dexterity: int = 10
    constitution: int = 10
    intelligence: int = 10
    wisdom: int = 10
    charisma: int = 10

    @staticmethod
    def modifier(score: int) -> int:
        return (score - 10) // 2

    @property
    def str_mod(self) -> int:
        return self.modifier(self.strength)

    @property
    def dex_mod(self) -> int:
        return self.modifier(self.dexterity)

    @property
    def con_mod(self) -> int:
        return self.modifier(self.constitution)

    @property
    def int_mod(self) -> int:
        return self.modifier(self.intelligence)

    @property
    def wis_mod(self) -> int:
        return self.modifier(self.wisdom)

    @property
    def cha_mod(self) -> int:
        return self.modifier(self.charisma)

    def mod_for(self, ability: Ability) -> int:
        mapping = {
            Ability.STR: self.str_mod,
            Ability.DEX: self.dex_mod,
            Ability.CON: self.con_mod,
            Ability.INT: self.int_mod,
            Ability.WIS: self.wis_mod,
            Ability.CHA: self.cha_mod,
        }
        return mapping[ability]

    def score_for(self, ability: Ability) -> int:
        mapping = {
            Ability.STR: self.strength,
            Ability.DEX: self.dexterity,
            Ability.CON: self.constitution,
            Ability.INT: self.intelligence,
            Ability.WIS: self.wisdom,
            Ability.CHA: self.charisma,
        }
        return mapping[ability]


@dataclass
class Action:
    """Attack or special ability usable in combat."""

    name: str
    action_type: ActionType = ActionType.ACTION
    ability: Ability = Ability.STR
    """Ability used for the attack roll modifier."""
    attack_bonus_extra: int = 0
    """Flat bonus on top of ability mod + proficiency (magic weapons, etc.)."""
    uses_proficiency: bool = True
    damage_formula: str = "1d6"
    """Dice expression for damage dice + flat bonus already baked in, e.g. '1d8+3'."""
    damage_type: DamageType = DamageType.SLASHING
    cooldown_turns: int = 0
    """Turns until usable again after use (0 = at-will)."""
    apply_condition: Condition | None = None
    condition_duration_turns: int = 1
    is_attack: bool = True
    """If False, skip attack roll (auto-hit / self buff — MVP treats as auto-hit)."""
    range_cells: int = 1
    """Reach/range in grid cells (1 = melee 5 ft, 6 = 30 ft, etc.)."""
    description: str = ""
    save_ability: Ability | None = None
    """If set, targets make a saving throw instead of (or after) attack resolution for AOE."""
    save_dc: int | None = None
    """Fixed DC; if None and save_ability set, use 8 + proficiency + caster ability mod."""
    half_damage_on_save: bool = True
    aoe_radius: int = 0
    """Chebyshev radius around target cell; 0 = single-target."""
    tags: list[str] = field(default_factory=list)
    """Flags: finesse, light, ranged, sneak_attack_weapon, second_wind, dash, disengage, dodge, …"""

    def attack_bonus(self, entity: "Entity") -> int:
        bonus = entity.stats.mod_for(self.ability) + self.attack_bonus_extra
        if self.uses_proficiency:
            bonus += entity.proficiency_bonus
        return bonus

    def resolve_save_dc(self, caster: "Entity") -> int:
        if self.save_dc is not None:
            return int(self.save_dc)
        return 8 + caster.proficiency_bonus + caster.stats.mod_for(self.ability)

    @property
    def is_aoe(self) -> bool:
        return self.aoe_radius > 0

    def has_tag(self, tag: str) -> bool:
        return tag in self.tags


@dataclass
class TurnResources:
    """Per-turn action economy (SRD MVP; reactions live on Entity)."""

    action: bool = True
    bonus_action: bool = True
    movement: int = 0  # cells remaining this turn (1 cell = 5 ft)

    def reset(self, speed_cells: int) -> None:
        self.action = True
        self.bonus_action = True
        self.movement = speed_cells

    def can_spend(self, action_type: ActionType) -> bool:
        if action_type is ActionType.ACTION:
            return self.action
        return self.bonus_action

    def spend(self, action_type: ActionType) -> None:
        if action_type is ActionType.ACTION:
            self.action = False
        else:
            self.bonus_action = False


@dataclass
class TimedCondition:
    condition: Condition
    remaining_turns: int


@dataclass
class Entity:
    """A combatant on one side of an encounter."""

    name: str
    team: str
    max_hp: int
    ac: int
    stats: Stats = field(default_factory=Stats)
    speed_feet: int = 30
    """Legacy feet; converted to cells via // 5 if ``speed_cells`` omitted."""
    speed_cells: int | None = None
    """Movement budget in grid cells (default 6 = 30 ft)."""
    position: tuple[int, int] = (0, 0)
    proficiency_bonus: int = 2
    hp: int | None = None
    actions: list[Action] = field(default_factory=list)
    conditions: list[TimedCondition] = field(default_factory=list)
    id: str = field(default_factory=lambda: str(uuid4()))
    visual_id: str = ""
    """Optional key into data/characters.json for combat sprites."""
    level: int = 1
    """Character level (sneak attack dice, second wind, etc.)."""
    traits: list[str] = field(default_factory=list)
    """Passive traits, e.g. sneak_attack."""
    uses_death_saves: bool = False
    """If True, 0 HP → unconscious + death saves (heroes); monsters die at 0."""
    death_save_successes: int = 0
    death_save_failures: int = 0
    is_stabilized: bool = False
    is_permanently_dead: bool = False
    reaction_available: bool = True
    """One reaction per round; restored at the start of this creature's turn."""
    is_disengaged: bool = False
    """True after Disengage until the start of this creature's next turn."""
    # Runtime
    initiative: int = 0
    resources: TurnResources = field(default_factory=TurnResources)
    action_cooldowns: dict[str, int] = field(default_factory=dict)

    def has_trait(self, trait: str) -> bool:
        return trait in self.traits

    def __post_init__(self) -> None:
        if self.hp is None:
            self.hp = self.max_hp
        if self.speed_cells is None:
            self.speed_cells = max(1, int(self.speed_feet) // 5)
        self.resources.reset(self.speed_cells)

    @property
    def speed(self) -> int:
        """Movement speed in cells for the current turn budget."""
        return int(self.speed_cells or max(1, self.speed_feet // 5))

    @property
    def is_alive(self) -> bool:
        """Still in the encounter (includes unconscious heroes making death saves)."""
        if self.is_permanently_dead:
            return False
        if (self.hp or 0) > 0:
            return True
        return self.uses_death_saves and self.has_condition(Condition.UNCONSCIOUS)

    @property
    def is_active_in_combat(self) -> bool:
        """Can fight this turn: alive, conscious, HP > 0."""
        if not self.is_alive or self.is_permanently_dead:
            return False
        if self.has_condition(Condition.UNCONSCIOUS):
            return False
        return (self.hp or 0) > 0

    def has_condition(self, condition: Condition) -> bool:
        return any(c.condition is condition for c in self.conditions)

    def add_condition(self, condition: Condition, duration_turns: int) -> None:
        for existing in self.conditions:
            if existing.condition is condition:
                if duration_turns < 0:
                    existing.remaining_turns = -1
                else:
                    existing.remaining_turns = max(existing.remaining_turns, duration_turns)
                return
        self.conditions.append(TimedCondition(condition, duration_turns))

    def remove_condition(self, condition: Condition) -> bool:
        before = len(self.conditions)
        self.conditions = [c for c in self.conditions if c.condition is not condition]
        return len(self.conditions) < before

    def tick_conditions_end_of_turn(self) -> list[Condition]:
        """Decrement condition durations; return those that expired.

        UNCONSCIOUS with remaining_turns < 0 never expires (cleared by heal / death).
        """
        expired: list[Condition] = []
        kept: list[TimedCondition] = []
        for timed in self.conditions:
            # Sticky until cleared explicitly (heal / start of own turn).
            if timed.remaining_turns < 0 and timed.condition in (
                Condition.UNCONSCIOUS,
                Condition.DODGING,
            ):
                kept.append(timed)
                continue
            timed.remaining_turns -= 1
            if timed.remaining_turns <= 0:
                expired.append(timed.condition)
            else:
                kept.append(timed)
        self.conditions = kept
        return expired

    def tick_cooldowns(self) -> None:
        for name in list(self.action_cooldowns.keys()):
            self.action_cooldowns[name] = max(0, self.action_cooldowns[name] - 1)
            if self.action_cooldowns[name] <= 0:
                del self.action_cooldowns[name]

    def cooldown_ready(self, action: Action) -> bool:
        return self.action_cooldowns.get(action.name, 0) <= 0

    def start_cooldown(self, action: Action) -> None:
        if action.cooldown_turns > 0:
            self.action_cooldowns[action.name] = action.cooldown_turns

    def can_act(self) -> bool:
        if not self.is_alive or self.is_permanently_dead:
            return False
        if self.has_condition(Condition.UNCONSCIOUS):
            return False
        if self.has_condition(Condition.STUNNED) or self.has_condition(Condition.INCAPACITATED):
            return False
        return (self.hp or 0) > 0

    def reset_death_saves(self) -> None:
        self.death_save_successes = 0
        self.death_save_failures = 0
        self.is_stabilized = False

    def attack_roll_mode_counts(self) -> tuple[int, int]:
        """Return (advantage_sources, disadvantage_sources) for attack rolls."""
        adv = 0
        dis = 0
        if self.has_condition(Condition.POISONED):
            dis += 1
        if self.has_condition(Condition.PRONE):
            dis += 1
        if self.has_condition(Condition.UNCONSCIOUS):
            # Attacks against unconscious have advantage (attacker side handled in engine)
            pass
        return adv, dis

    def apply_damage(self, amount: int) -> int:
        """Apply damage; return actual HP lost. Does not resolve death saves."""
        if amount <= 0 or self.is_permanently_dead:
            return 0
        # Downed heroes stay at 0; caller adds death-save failures
        if self.uses_death_saves and self.has_condition(Condition.UNCONSCIOUS) and (self.hp or 0) <= 0:
            return 0
        before = self.hp or 0
        self.hp = max(0, before - amount)
        return before - (self.hp or 0)

    def heal(self, amount: int) -> int:
        if amount <= 0 or self.is_permanently_dead:
            return 0
        before = self.hp or 0
        self.hp = min(self.max_hp, before + amount)
        return (self.hp or 0) - before


def living(entities: Iterable[Entity]) -> list[Entity]:
    return [e for e in entities if e.is_alive]


def active_combatants(entities: Iterable[Entity]) -> list[Entity]:
    return [e for e in entities if e.is_active_in_combat]
