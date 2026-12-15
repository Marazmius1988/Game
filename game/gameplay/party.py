"""Runtime party/adventure state shared across scenes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from game.gameplay.inventory import Inventory
from game.gameplay.narrator import NarratorState
from game.gameplay.quests import QuestLog

if TYPE_CHECKING:
    from game.characters.stats import CharacterSheet


# Lead hero on WorldScene + up to 3 companions in combat
MAX_PARTY_SIZE = 4


@dataclass
class PartyState:
    inventory: Inventory = field(default_factory=Inventory)
    quests: QuestLog = field(default_factory=QuestLog)
    # npc_id -> set of seen node/topic ids
    npc_memory: dict[str, set[str]] = field(default_factory=dict)
    # global story flags
    flags: dict[str, bool] = field(default_factory=dict)
    # shop stock remaining; None key means use defaults from shop def
    shop_stock: dict[str, dict[str, int]] = field(default_factory=dict)
    narrator: NarratorState = field(default_factory=NarratorState)
    xp: int = 0
    """Accumulated XP (milestones may still gate level-ups)."""
    companions: list["CharacterSheet"] = field(default_factory=list)
    """Extra combatants beyond the lead hero on WorldScene / InteriorScene."""
    looted_objects: set[str] = field(default_factory=set)
    """Keys ``interior_id:object_id`` for floor pickups already taken."""
    road_steps: int = 0
    """Tiles walked outside safe zones since last encounter roll."""
    encounter_cooldown: int = 0
    """Tiles remaining before another roadside encounter can roll."""

    def remembered(self, npc_id: str, topic: str) -> bool:
        return topic in self.npc_memory.get(npc_id, set())

    def remember(self, npc_id: str, topic: str) -> None:
        self.npc_memory.setdefault(npc_id, set()).add(topic)

    def flag(self, name: str) -> bool:
        return bool(self.flags.get(name, False))

    def set_flag(self, name: str, value: bool = True) -> None:
        self.flags[name] = value

    def loot_key(self, interior_id: str, object_id: str) -> str:
        return f"{interior_id}:{object_id}"

    def has_looted(self, interior_id: str, object_id: str) -> bool:
        return self.loot_key(interior_id, object_id) in self.looted_objects

    def mark_looted(self, interior_id: str, object_id: str) -> None:
        self.looted_objects.add(self.loot_key(interior_id, object_id))

    @property
    def party_size(self) -> int:
        """Lead (1) + companions; combat cap is MAX_PARTY_SIZE."""
        return 1 + len(self.companions)

    def has_companion(self, companion_id: str) -> bool:
        cid = companion_id.strip().lower()
        return any((c.companion_id or "").lower() == cid for c in self.companions)

    def companion_by_id(self, companion_id: str) -> "CharacterSheet | None":
        cid = companion_id.strip().lower()
        for c in self.companions:
            if (c.companion_id or "").lower() == cid:
                return c
        return None

    def add_companion(self, sheet: "CharacterSheet") -> tuple[bool, str]:
        """Recruit a companion sheet. Returns (ok, message)."""
        if not sheet.companion_id:
            return False, "У спутника нет id шаблона."
        if self.has_companion(sheet.companion_id):
            return False, f"{sheet.name} уже в отряде."
        if self.party_size >= MAX_PARTY_SIZE:
            return False, f"В отряде уже {MAX_PARTY_SIZE} бойца."
        self.companions.append(sheet)
        self.set_flag(f"companion_{sheet.companion_id}")
        return True, f"{sheet.name} присоединяется к отряду."

    def remove_companion(self, companion_id: str) -> tuple[bool, str]:
        cid = companion_id.strip().lower()
        for i, c in enumerate(self.companions):
            if (c.companion_id or "").lower() == cid:
                name = c.name
                del self.companions[i]
                self.set_flag(f"companion_{c.companion_id}", False)
                return True, f"{name} покидает отряд."
        return False, "Такого спутника нет в отряде."

    def use_healing_potion_on(
        self,
        target: "CharacterSheet",
        *,
        potion_id: str = "potion_healing",
        rng=None,
    ) -> tuple[bool, str]:
        """
        Spend one healing potion from the shared inventory on ``target``.

        Restores ``2d4+2`` HP (same as combat potion). Returns (ok, message).
        """
        from game.core.dice import roll_expr
        from game.gameplay.items_catalog import get_item

        if target.hp >= target.max_hp:
            return False, f"{target.name} уже в полном здравии."
        if not self.inventory.has(potion_id):
            try:
                name = get_item(potion_id).name
            except KeyError:
                name = potion_id
            return False, f"В инвентаре нет: {name}."
        ok, msg = self.inventory.remove(potion_id, 1)
        if not ok:
            return False, msg
        amount = int(roll_expr("2d4+2", rng))
        before = int(target.hp)
        target.hp = min(int(target.max_hp), before + amount)
        healed = int(target.hp) - before
        try:
            pname = get_item(potion_id).name
        except KeyError:
            pname = "Зелье"
        return True, f"{target.name}: +{healed} HP ({pname}). Сейчас {target.hp}/{target.max_hp}."

    def roster_lines(self, lead: "CharacterSheet | None" = None) -> list[str]:
        """Compact HP lines for HUD (lead optional + companions)."""
        lines: list[str] = []
        if lead is not None:
            lines.append(f"★ {lead.name} {lead.hp}/{lead.max_hp}")
        for c in self.companions:
            lines.append(f"· {c.name} {c.hp}/{c.max_hp}")
        return lines
