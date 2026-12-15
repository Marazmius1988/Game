"""Merchant shop UI."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Sequence

import pygame

from game import config
from game.gameplay.items_catalog import format_cp, get_item
from game.gameplay.trade import buy, shop_listings, stock_left
from game.gfx.fonts import get_font
from game.scenes.base import Scene

if TYPE_CHECKING:
    from game.scenes.interior import InteriorScene


class ShopScene(Scene):
    def __init__(self, interior: "InteriorScene", shop_id: str) -> None:
        self.interior = interior
        self.party = interior.world.party
        self.shop_id = shop_id
        self.listings = shop_listings(shop_id)
        self.index = 0
        self._font = get_font("consolas", 18)
        self._small = get_font("consolas", 15)
        self._msg = "Без торга." if shop_id == "bildrath" else "Вино всегда есть."
        titles = {"bildrath": "Лавка Бильдрата", "arik": "Бар Арика"}
        self.title = titles.get(shop_id, "Торговля")

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if event.type != pygame.KEYDOWN:
                continue
            if event.key in (pygame.K_ESCAPE, pygame.K_e):
                return self.interior
            if not self.listings:
                continue
            if event.key in (pygame.K_UP, pygame.K_w):
                self.index = (self.index - 1) % len(self.listings)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.index = (self.index + 1) % len(self.listings)
            elif event.key == pygame.K_RETURN:
                item_id = self.listings[self.index].item_id
                self._msg = buy(self.party, self.shop_id, item_id)
        return None

    def update(self, dt: float) -> Optional[Scene]:
        return None

    def draw(self, surface: pygame.Surface) -> None:
        self.interior.draw(surface)
        panel = pygame.Surface((520, 400), pygame.SRCALPHA)
        panel.fill((10, 12, 18, 235))
        surface.blit(panel, (80, 80))
        surface.blit(self._font.render(self.title, True, config.COLOR_ACCENT), (100, 100))
        surface.blit(
            self._small.render(self.party.inventory.summary_line(), True, config.COLOR_TEXT),
            (100, 130),
        )
        y = 170
        for i, listing in enumerate(self.listings):
            item = get_item(listing.item_id)
            left = stock_left(self.party, self.shop_id, listing.item_id, listing.stock)
            stock_txt = "∞" if left is None else str(left)
            prefix = ">" if i == self.index else " "
            color = (255, 220, 120) if i == self.index else config.COLOR_MUTED
            line = f"{prefix} {item.name} — {format_cp(listing.price_cp)}  [{stock_txt}]"
            surface.blit(self._small.render(line, True, color), (110, y))
            y += 26
        surface.blit(self._small.render(self._msg, True, (180, 200, 160)), (100, 430))
        surface.blit(
            self._small.render("↑↓ выбор · Enter — купить · Esc — закрыть", True, config.COLOR_MUTED),
            (100, 460),
        )
