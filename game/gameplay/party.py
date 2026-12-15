"""Runtime party/adventure state shared across scenes."""

from __future__ import annotations

from dataclasses import dataclass, field

from game.gameplay.inventory import Inventory
from game.gameplay.narrator import NarratorState
from game.gameplay.quests import QuestLog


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

    def remembered(self, npc_id: str, topic: str) -> bool:
        return topic in self.npc_memory.get(npc_id, set())

    def remember(self, npc_id: str, topic: str) -> None:
        self.npc_memory.setdefault(npc_id, set()).add(topic)

    def flag(self, name: str) -> bool:
        return bool(self.flags.get(name, False))

    def set_flag(self, name: str, value: bool = True) -> None:
        self.flags[name] = value
