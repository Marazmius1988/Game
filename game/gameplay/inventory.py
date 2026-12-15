"""Player inventory, gold, unique story-item grants."""

from __future__ import annotations

from dataclasses import dataclass, field

from game.gameplay.items_catalog import ItemDef, format_cp, get_item


@dataclass
class Inventory:
    copper: int = 1500  # 15 gp starting — enough for Bildrath markups
    stacks: dict[str, int] = field(default_factory=dict)
    unique_received: set[str] = field(default_factory=set)

    def count(self, item_id: str) -> int:
        return self.stacks.get(item_id, 0)

    def has(self, item_id: str) -> bool:
        return self.count(item_id) > 0

    def can_receive_unique(self, item_id: str) -> bool:
        item = get_item(item_id)
        if not item.unique:
            return True
        return item_id not in self.unique_received and not self.has(item_id)

    def add(self, item_id: str, qty: int = 1) -> tuple[bool, str]:
        if qty <= 0:
            return False, "Нечего брать."
        item = get_item(item_id)
        if item.unique:
            if not self.can_receive_unique(item_id):
                return False, f"{item.name} уже у вас — повторно не выдаётся."
            self.stacks[item_id] = 1
            self.unique_received.add(item_id)
            return True, f"Получено: {item.name}."
        self.stacks[item_id] = self.count(item_id) + qty
        return True, f"Получено: {item.name} x{qty}."

    def remove(self, item_id: str, qty: int = 1) -> tuple[bool, str]:
        have = self.count(item_id)
        if have < qty:
            return False, "Нет такого предмета."
        item = get_item(item_id)
        if item.unique:
            self.stacks.pop(item_id, None)
            # unique_received stays — cannot be given again by NPCs
        else:
            left = have - qty
            if left:
                self.stacks[item_id] = left
            else:
                self.stacks.pop(item_id, None)
        return True, f"Отдано: {item.name}."

    def can_afford(self, price_cp: int) -> bool:
        return self.copper >= price_cp

    def pay(self, price_cp: int) -> bool:
        if not self.can_afford(price_cp):
            return False
        self.copper -= price_cp
        return True

    def summary_line(self) -> str:
        n = sum(self.stacks.values())
        return f"Золото: {format_cp(self.copper)} · вещей: {n}"
