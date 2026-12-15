"""Merchant stock and purchase logic."""

from __future__ import annotations

from dataclasses import dataclass

from game.gameplay.items_catalog import format_cp, get_item
from game.gameplay.party import PartyState


@dataclass(frozen=True)
class ShopListing:
    item_id: str
    price_cp: int
    stock: int | None  # None = infinite


# Bildrath: list prices ×10; Arik wine infinite stock
SHOPS: dict[str, tuple[ShopListing, ...]] = {
    "bildrath": (
        ShopListing("shop_torch", 100, 20),
        ShopListing("shop_rope", 1000, 5),
        ShopListing("shop_rations", 500, 30),
        ShopListing("leather_armor", 10000, 1),
    ),
    "arik": (
        ShopListing("barovian_wine_cup", 1, None),
        ShopListing("barovian_wine_jug", 10, None),
    ),
}


def shop_listings(shop_id: str) -> tuple[ShopListing, ...]:
    return SHOPS.get(shop_id, ())


def stock_left(party: PartyState, shop_id: str, item_id: str, default: int | None) -> int | None:
    if default is None:
        return None
    stock = party.shop_stock.setdefault(shop_id, {})
    if item_id not in stock:
        stock[item_id] = default
    return stock[item_id]


def buy(party: PartyState, shop_id: str, item_id: str) -> str:
    listings = {s.item_id: s for s in shop_listings(shop_id)}
    if item_id not in listings:
        return "Этого здесь не продают."
    listing = listings[item_id]
    left = stock_left(party, shop_id, item_id, listing.stock)
    if left is not None and left <= 0:
        return "Товар закончился."
    item = get_item(item_id)
    if item.unique and not party.inventory.can_receive_unique(item_id):
        return f"{item.name} уже есть — повторно не купить."
    if not party.inventory.can_afford(listing.price_cp):
        return f"Не хватает монет (нужно {format_cp(listing.price_cp)})."
    party.inventory.pay(listing.price_cp)
    ok, msg = party.inventory.add(item_id, 1)
    if not ok:
        party.inventory.copper += listing.price_cp
        return msg
    if left is not None:
        party.shop_stock[shop_id][item_id] = left - 1
    return f"Куплено: {item.name} за {format_cp(listing.price_cp)}."
