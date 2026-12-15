"""Modal dialogue UI over world or interior."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game import config
from game.gameplay.dialogue import DialogueView, choose, start_dialogue
from game.gameplay.narrator import refresh_narrator
from game.gameplay.party import PartyState
from game.gfx.fonts import get_font
from game.scenes.base import Scene


class DialogueScene(Scene):
    def __init__(self, host: Scene, npc_object_id: str) -> None:
        self.host = host
        self.party: PartyState = getattr(host, "party", None) or host.world.party  # type: ignore[attr-defined]
        self.view: DialogueView | None = start_dialogue(npc_object_id, self.party)
        self._font = get_font("consolas", 18)
        self._small = get_font("consolas", 14)
        self._status: list[str] = []
        if self.view is None:
            self._status = ["С этим не о чем говорить."]
        elif self.view.log:
            self._status = list(self.view.log)

    def _world(self):
        return self.host if hasattr(self.host, "travel_to_location") else self.host.world  # type: ignore[attr-defined]

    def _sheet(self):
        world = self._world()
        return world.player.sheet

    def _maybe_combat(self) -> Optional[Scene]:
        if not self.view or not self.view.combat_encounter:
            return None
        from game.gameplay.encounters import ENCOUNTERS
        from game.scenes.combat_scene import CombatScene

        eid = self.view.combat_encounter
        if eid not in ENCOUNTERS:
            return None
        self.view.combat_encounter = None
        return CombatScene(self.host, ENCOUNTERS[eid])

    def _finish(self) -> Scene:
        combat = self._maybe_combat()
        if combat is not None:
            return combat
        world = self._world()
        refresh_narrator(
            self.party,
            location_id=world.campaign.location_id,
            interior_id=getattr(getattr(self.host, "interior", None), "id", "") or "",
        )
        if self.view and self.view.travel_to:
            return world.travel_to_location(self.view.travel_to)
        shop = self.view.open_shop if self.view else None
        if shop:
            from game.scenes.shop_ui import ShopScene
            from game.scenes.interior import InteriorScene

            if isinstance(self.host, InteriorScene):
                return ShopScene(self.host, shop)
        return self.host

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        if self.view is None or self.view.ended:
            for event in events:
                if event.type == pygame.KEYDOWN:
                    return self._finish()
            return None

        for event in events:
            if event.type != pygame.KEYDOWN:
                continue
            if event.key == pygame.K_ESCAPE:
                self.view.ended = True
                return self._finish()
            if pygame.K_1 <= event.key <= pygame.K_9:
                idx = event.key - pygame.K_1
                self.view = choose(
                    self.view, idx, self.party, sheet=self._sheet()
                )
                self._status = list(self.view.log)
                combat = self._maybe_combat()
                if combat is not None:
                    return combat
                if self.view.ended:
                    return self._finish()
            if event.key == pygame.K_RETURN and len(self.view.choices) == 1:
                self.view = choose(
                    self.view, 0, self.party, sheet=self._sheet()
                )
                self._status = list(self.view.log)
                combat = self._maybe_combat()
                if combat is not None:
                    return combat
                if self.view.ended:
                    return self._finish()
        return None

    def update(self, dt: float) -> Optional[Scene]:
        return None

    def draw(self, surface: pygame.Surface) -> None:
        self.host.draw(surface)
        panel = pygame.Surface((surface.get_width() - 80, 320), pygame.SRCALPHA)
        panel.fill((12, 12, 18, 230))
        surface.blit(panel, (40, surface.get_height() - 360))

        if self.view is None:
            surface.blit(self._font.render("…", True, config.COLOR_TEXT), (60, surface.get_height() - 340))
            surface.blit(
                self._small.render("…", True, config.COLOR_MUTED),
                (60, surface.get_height() - 80),
            )
            return

        y = surface.get_height() - 340
        text_x = 60
        # Pixel portrait bust (32×32 procedural, scaled up)
        from game.gfx.character_sprites import get_sprite_for_character, get_sprite_for_visual

        spr = get_sprite_for_character(self.view.npc_id, scale=2) or get_sprite_for_visual(
            self.view.npc_id, scale=2
        )
        if spr is not None:
            portrait = spr.portrait()
            big = pygame.transform.scale(portrait, (portrait.get_width() * 3, portrait.get_height() * 3))
            surface.blit(big, (56, y))
            text_x = 56 + big.get_width() + 16
        surface.blit(self._font.render(self.view.title, True, config.COLOR_ACCENT), (text_x, y))
        y += 36
        words = self.view.text.split()
        line = ""
        max_w = surface.get_width() - text_x - 60
        for word in words:
            test = (line + " " + word).strip()
            if self._small.size(test)[0] > max_w:
                surface.blit(self._small.render(line, True, config.COLOR_TEXT), (text_x, y))
                y += 20
                line = word
            else:
                line = test
        if line:
            surface.blit(self._small.render(line, True, config.COLOR_TEXT), (text_x, y))
            y += 28

        for i, ch in enumerate(self.view.choices):
            surface.blit(
                self._small.render(f"{i + 1}. {ch.text}", True, (220, 200, 140)),
                (text_x + 10, y),
            )
            y += 22

        for msg in self._status[-3:]:
            surface.blit(self._small.render(msg, True, (160, 200, 160)), (60, y))
            y += 18

        surface.blit(
            self._small.render("…", True, config.COLOR_MUTED),
            (60, surface.get_height() - 50),
        )
