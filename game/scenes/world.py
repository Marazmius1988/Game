"""Overworld: Death House grounds or Village of Barovia."""

from __future__ import annotations

from typing import Optional, Sequence

import pygame

from game import config
from game.campaign import CampaignState, get_location
from game.characters.stats import CharacterSheet
from game.entities.player import Player
from game.gameplay.dialogue import dialogue_id_for_npc
from game.gameplay.journal_panel import JournalPanel
from game.gameplay.narrator import draw_gm_bar, refresh_narrator, tick_narrator
from game.gameplay.party import PartyState
from game.gfx.atmosphere import Atmosphere, default_outdoor
from game.gfx.fonts import get_font
from game.gfx.hud_layout import centered_camera, compute_hud_anchors
from game.gfx.hud_panel import blit_text_panel
from game.gfx.party_hud import draw_party_roster
from game.scenes.base import Scene
from game.world.interior import has_interior
from game.world.map import Building, MapNpc, TileMap


class WorldScene(Scene):
    def __init__(self, sheet: CharacterSheet | None = None, *, party: PartyState | None = None) -> None:
        self.campaign = CampaignState.new_game()
        self.party = party or PartyState()
        loc = self.campaign.location
        map_id = loc.map_id or "village_barovia"
        self.map = TileMap.load(map_id)
        self.map.ensure_baked()
        spawn_x, spawn_y = self.map.player_spawn_pixels()
        self.player = Player(x=spawn_x, y=spawn_y, sheet=sheet)
        self.camera_x = 0.0
        self.camera_y = 0.0
        self._font = get_font("consolas", 16)
        self._hint = self._font.render(
            "WASD · E — войти/говорить · F — напасть · J — журнал/инвентарь · Esc — пауза",
            True,
            config.COLOR_MUTED,
        )
        self._campaign_line = self._font.render(
            self.campaign.summary_line(), True, config.COLOR_TEXT
        )
        self._sheet_line = self._font.render(
            self.player.sheet.summary_line(), True, (210, 200, 170)
        )
        self._poi_cache: dict[str, pygame.Surface] = {}
        self._msg_cache: dict[str, pygame.Surface] = {}
        self._vignette: pygame.Surface | None = None
        self.atmosphere: Atmosphere = default_outdoor()
        self._status_msg = ""
        self._status_timer = 0.0
        self._hud_scroll = 0
        self._hud_max_scroll = 0
        self._show_journal = False
        self._journal = JournalPanel()
        self._last_tile: tuple[int, int] | None = None
        self._update_camera()
        self._refresh_gm()

    @classmethod
    def from_save(cls, data: dict) -> "WorldScene":
        world = cls(sheet=data["sheet"], party=data["party"])
        world.campaign = data["campaign"]
        map_id = data.get("map_id") or world.campaign.location.map_id or "village_barovia"
        world.map = TileMap.load(map_id)
        world.map.ensure_baked()
        world.player.x = float(data["player_x"])
        world.player.y = float(data["player_y"])
        world._campaign_line = world._font.render(
            world.campaign.summary_line(), True, config.COLOR_TEXT
        )
        world._update_camera()
        world._refresh_gm()
        return world

    def _refresh_gm(self) -> None:
        refresh_narrator(
            self.party,
            location_id=self.campaign.location_id,
            interior_id="",
        )

    def travel_to_location(self, location_id: str) -> "WorldScene":
        loc = get_location(location_id)
        self.campaign.location_id = location_id
        self.campaign.flags["prologue_done"] = True
        self.campaign.flags["arrived_barovia"] = True
        self.party.set_flag("prologue_done")
        self.party.set_flag("arrived_barovia")
        map_id = loc.map_id or location_id
        self.map = TileMap.load(map_id)
        self.map.ensure_baked()
        spawn_x, spawn_y = self.map.player_spawn_pixels()
        self.player.x = spawn_x
        self.player.y = spawn_y
        self._campaign_line = self._font.render(
            self.campaign.summary_line(), True, config.COLOR_TEXT
        )
        self._status_msg = f"Туман редеет… Впереди — {loc.name}."
        self._status_timer = 4.0
        self._update_camera()
        self._refresh_gm()
        return self

    def _get_vignette(self, size: tuple[int, int]) -> pygame.Surface:
        if self._vignette is None or self._vignette.get_size() != size:
            fog = pygame.Surface(size, pygame.SRCALPHA)
            fog.fill((70, 80, 90, 40))
            self._vignette = fog
        return self._vignette

    def _label(self, cache: dict[str, pygame.Surface], key: str, color) -> pygame.Surface:
        cached = cache.get(key)
        if cached is None:
            cached = self._font.render(key, True, color)
            cache[key] = cached
        return cached

    def _tile(self) -> tuple[int, int]:
        return (
            int(self.player.x // config.TILE_SIZE),
            int(self.player.y // config.TILE_SIZE),
        )

    def _nearby_building(self) -> Building | None:
        px, py = self._tile()
        return self.map.building_at(px, py, interactive_only=True)

    def _nearby_npc(self) -> MapNpc | None:
        px, py = self._tile()
        return self.map.npc_at(px, py, radius=1)

    def _try_assault(self) -> Optional[Scene]:
        from game.gameplay.encounters import (
            ENCOUNTERS,
            assault_encounter_for_npc,
            is_plot_critical,
        )
        from game.scenes.combat_scene import CombatScene

        npc = self._nearby_npc()
        if npc is None:
            self._status_msg = "Рядом никого, на кого можно напасть."
            self._status_timer = 2.0
            return None
        if is_plot_critical(npc.id):
            self._status_msg = f"{npc.name} важен для сюжета — нападать нельзя."
            self._status_timer = 3.0
            return None
        spec = assault_encounter_for_npc(npc.id)
        if spec is None:
            self._status_msg = f"С {npc.name} драться не получится."
            self._status_timer = 2.5
            return None
        if self.party.flag(spec.clear_flag):
            self._status_msg = f"{npc.name} уже повержен."
            self._status_timer = 2.0
            return None
        return CombatScene(self, ENCOUNTERS[spec.id])

    def _interact(self) -> Optional[Scene]:
        npc = self._nearby_npc()
        if npc is not None and dialogue_id_for_npc(npc.id):
            from game.scenes.dialogue_ui import DialogueScene

            return DialogueScene(self, npc.id)
        if npc is not None:
            self._status_msg = npc.examine or npc.name
            self._status_timer = 3.0
            return None

        building = self._nearby_building()
        if building is None:
            self._status_msg = "Здесь не к чему подойти."
            self._status_timer = 2.0
            return None
        # Optional: require speaking to children before entering
        if (
            building.id == "death_house_manor"
            and not self.party.flag("death_house_invited")
            and not self.party.quests.is_done("death_house")
        ):
            self._status_msg = "Дети на тропе зовут вас. Сначала поговорите с ними."
            self._status_timer = 3.5
            return None
        interior_id = building.interior_id or building.id
        if has_interior(interior_id):
            from game.scenes.interior import InteriorScene

            return InteriorScene(self, interior_id)
        hint = building.interact_hint or f"{building.name} (скоро)."
        self._status_msg = hint
        self._status_timer = 4.5
        return None

    def _update_camera(self) -> None:
        self.camera_x, self.camera_y = centered_camera(
            self.map.width * config.TILE_SIZE,
            self.map.height * config.TILE_SIZE,
            self.player.x,
            self.player.y,
        )

    def handle_events(self, events: Sequence[pygame.event.Event]) -> Optional[Scene]:
        for event in events:
            if event.type == pygame.MOUSEWHEEL and not self._show_journal:
                self._hud_scroll = max(
                    0, min(self._hud_max_scroll, self._hud_scroll - event.y * 28)
                )
                continue
            if event.type != pygame.KEYDOWN:
                continue
            if event.key == pygame.K_j:
                self._show_journal = not self._show_journal
                if self._show_journal:
                    self._journal.reset()
                continue
            if self._show_journal:
                keep, msg = self._journal.handle_key(event.key, self.party, self.player.sheet)
                self._show_journal = keep
                if msg:
                    self._status_msg = msg
                    self._status_timer = 4.0
                    self._hud_scroll = 0
                continue
            if event.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                step = 48 if event.key == pygame.K_PAGEDOWN else -48
                self._hud_scroll = max(0, min(self._hud_max_scroll, self._hud_scroll + step))
                continue
            if event.key == pygame.K_ESCAPE:
                from game.scenes.pause import PauseScene

                return PauseScene(self)
            if event.key == pygame.K_e:
                return self._interact()
            if event.key == pygame.K_f:
                return self._try_assault()
        return None

    def update(self, dt: float) -> Optional[Scene]:
        if self._show_journal:
            return None
        dt = min(dt, 1.0 / 20.0)
        keys = pygame.key.get_pressed()
        self.player.update(dt, keys, self.map)
        self._update_camera()
        self.atmosphere.update(
            dt, width=config.WINDOW_WIDTH, height=config.WINDOW_HEIGHT
        )
        tick_narrator(self.party, dt)
        if self._status_timer > 0:
            self._status_timer = max(0.0, self._status_timer - dt)
            if self._status_timer <= 0:
                self._status_msg = ""
        return self._tick_road_encounters()

    def _tick_road_encounters(self) -> Optional[Scene]:
        """Random roadside fights on village outskirts (not near buildings)."""
        if self.campaign.location_id != "village_barovia":
            return None
        tile = self._tile()
        if self._last_tile is None:
            self._last_tile = tile
            return None
        if tile == self._last_tile:
            return None
        self._last_tile = tile
        from game.gameplay.road_encounters import in_safe_zone, tick_road_steps
        from game.scenes.encounter_event import EncounterEventScene

        safe = in_safe_zone(self.map, tile[0], tile[1])
        # Deterministic-ish seed from party xp + tile for mild reproducibility
        import random

        rng = random.Random(
            (self.party.xp * 1009 + tile[0] * 17 + tile[1] * 31 + self.party.road_steps) & 0xFFFFFFFF
        )
        hit = tick_road_steps(self.party, safe=safe, rng=rng)
        if hit is None:
            return None
        return EncounterEventScene(self, hit, rng=rng)

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((18, 16, 20))
        self.map.draw(surface, self.camera_x, self.camera_y)
        self.player.draw(surface, self.camera_x, self.camera_y)
        self.atmosphere.draw(
            surface, camera_x=self.camera_x, camera_y=self.camera_y
        )
        surface.blit(self._get_vignette(surface.get_size()), (0, 0))

        anchors = compute_hud_anchors(
            self.map.width * config.TILE_SIZE,
            self.map.height * config.TILE_SIZE,
            self.camera_x,
            self.camera_y,
            window_w=surface.get_width(),
            window_h=surface.get_height(),
        )
        text_lines: list[tuple[str, tuple[int, int, int]]] = [
            (self.campaign.summary_line(), config.COLOR_TEXT),
            (self.player.sheet.summary_line(), (210, 200, 170)),
            (
                "WASD · E — войти/говорить · F — напасть · J — журнал · Esc — пауза",
                config.COLOR_MUTED,
            ),
        ]
        npc = self._nearby_npc()
        building = self._nearby_building()
        if npc is not None:
            prompt = f"E — говорить: {npc.name}"
            if (
                npc.id == "rose"
                and self.party.flag("death_house_ritual_seen")
                and not self.party.flag("death_house_escaped")
            ):
                prompt = "E — Роза: сказать правду и уйти в деревню"
            text_lines.append((prompt, (180, 160, 120)))
        elif building is not None:
            prompt = f"E — войти: {building.name}"
            if building.chapter_area:
                prompt = f"E — войти [{building.chapter_area}] {building.name}"
            text_lines.append((prompt, (180, 160, 120)))
        elif (
            self.campaign.location_id == "death_house"
            and self.party.flag("death_house_ritual_seen")
            and not self.party.flag("death_house_escaped")
        ):
            text_lines.append(
                (
                    "Пролог: найдите Розу на тропе и скажите правду — иначе из долины не уйти",
                    (200, 170, 120),
                )
            )
        if self._status_msg:
            text_lines.append((self._status_msg, (220, 200, 160)))
        if self._hud_max_scroll > 0:
            text_lines.append(
                ("PgUp/PgDn или колёсико — прокрутка текста", config.COLOR_MUTED)
            )

        max_h = max(80, anchors.inv_y - anchors.info_y - 12)
        panel = blit_text_panel(
            surface,
            self._font,
            text_lines,
            x=anchors.info_x,
            y=anchors.info_y,
            max_width=anchors.info_max_width,
            max_height=max_h,
            scroll_y=self._hud_scroll,
        )
        self._hud_max_scroll = panel.max_scroll
        self._hud_scroll = min(self._hud_scroll, panel.max_scroll)
        info_bottom = panel.bottom_y
        roster_y = (
            info_bottom + 8
            if anchors.gutter in {"right", "overlay"} and self.party.companions
            else anchors.roster_y
        )
        draw_party_roster(
            surface,
            self.party,
            self.player.sheet,
            y=roster_y,
        )
        blit_text_panel(
            surface,
            self._font,
            [(self.party.inventory.summary_line(), (180, 180, 160))],
            x=anchors.inv_x,
            y=anchors.inv_y,
            max_width=anchors.inv_max_width,
        )

        draw_gm_bar(surface, self.party)

        if self._show_journal:
            self._journal.draw(
                surface,
                self.party,
                self.player.sheet,
                lambda text, color: self._label(self._poi_cache, text, color),
            )
