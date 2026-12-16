"""Inside a building: walk, talk to NPCs, examine, exit."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Optional, Sequence

import pygame

from game import config
from game.entities.player import Player
from game.gameplay.dialogue import dialogue_id_for_npc
from game.gameplay.journal_panel import JournalPanel
from game.gameplay.narrator import draw_gm_bar, refresh_narrator, tick_narrator
from game.gfx.atmosphere import Atmosphere, default_interior
from game.gfx.fonts import get_font
from game.gfx.hud_layout import centered_camera, compute_hud_anchors
from game.gfx.hud_panel import blit_text_panel
from game.gfx.party_hud import draw_party_roster
from game.scenes.base import Scene
from game.world.interior import InteriorMap, get_interior

if TYPE_CHECKING:
    from game.scenes.world import WorldScene


class InteriorScene(Scene):
    def __init__(self, world: "WorldScene", interior_id: str) -> None:
        self.world = world
        base = get_interior(interior_id)
        # Per-visit copy so pickups do not mutate the global interior cache.
        kept = []
        for o in base.objects:
            if world.party.has_looted(interior_id, o.id):
                continue
            # Recruited companions no longer linger as talkable furniture NPCs
            if o.kind == "npc" and world.party.has_companion(o.id):
                continue
            if o.id == "doru" and (
                world.party.flag("doru_defeated") or world.party.flag("doru_locked")
            ):
                continue
            # Already in bags (unique / prior save) → hide and remember as looted
            if o.kind == "item" and o.item_id and world.party.inventory.has(o.item_id):
                world.party.mark_looted(interior_id, o.id)
                continue
            kept.append(o)
        self.interior: InteriorMap = replace(base, objects=kept, _baked=None)
        self.interior.ensure_baked()
        sx, sy = self.interior.spawn_pixels()
        self.player = Player(x=sx, y=sy, sheet=world.player.sheet)
        # Keep walk speed feel similar when interiors use larger tiles.
        scale = self.interior.tile_size / config.TILE_SIZE
        self.player.speed = config.PLAYER_SPEED * scale
        self.camera_x = 0.0
        self.camera_y = 0.0
        self._font = get_font("consolas", 16)
        self._title_font = get_font("consolas", 18)
        self._hint = self._font.render(
            "WASD · E осмотр · F бой · J журнал · Esc наружу",
            True,
            config.COLOR_MUTED,
        )
        self._msg = ""
        self._msg_timer = 0.0
        self._hud_scroll = 0
        self._hud_max_scroll = 0
        self._cache: dict[str, pygame.Surface] = {}
        self._show_journal = False
        self._journal = JournalPanel()
        self._pending_combat: str | None = None
        self._pending_dialogue: str | None = None
        self.atmosphere: Atmosphere = default_interior()
        self._update_camera()
        self._sync_interior_lights()
        refresh_narrator(
            self.world.party,
            location_id=self.world.campaign.location_id,
            interior_id=self.interior.id,
        )
        from game.gameplay.encounters import ambush_for_interior

        ambush = ambush_for_interior(self.interior.id, self.world.party)
        if ambush is not None:
            self._pending_combat = ambush.id
        elif (
            self.interior.id == "church_basement"
            and not self.world.party.flag("doru_defeated")
            and not self.world.party.flag("doru_locked")
            and not self.world.party.flag("doru_met")
        ):
            self._pending_dialogue = "doru"
            self.world.party.quests.start("church_doru", 1)
            self.world.party.quests.set_stage("church_doru", 1)

    def _sync_interior_lights(self) -> None:
        """Warm flicker around hearths, torches, lamps, altars."""
        self.atmosphere.clear_lights()
        ts = self.interior.tile_size
        for obj in self.interior.objects:
            key = f"{obj.id} {obj.name}".lower()
            if "кресл" in key or "chair" in key:
                continue
            if any(
                w in key
                for w in ("очаг", "hearth", "fireplace", "факел", "torch", "ламп", "lamp", "алтар", "altar", "свеч")
            ) or ("камин" in key and "кресл" not in key):
                self.atmosphere.add_light(
                    obj.x * ts + ts / 2,
                    obj.y * ts + ts / 2,
                    radius=ts * 2.2,
                    flicker=1.4,
                )

    def _label(self, text: str, color) -> pygame.Surface:
        key = f"{text}|{color}"
        if key not in self._cache:
            self._cache[key] = self._font.render(text, True, color)
        return self._cache[key]

    def _update_camera(self) -> None:
        map_w, map_h = self.interior.pixel_size()
        self.camera_x, self.camera_y = centered_camera(
            map_w, map_h, self.player.x, self.player.y
        )

    def _tile(self) -> tuple[int, int]:
        ts = self.interior.tile_size
        return (
            int(self.player.x // ts),
            int(self.player.y // ts),
        )

    def _exit_to_world(self) -> "WorldScene":
        b = next((x for x in self.world.map.buildings if x.id == self.interior.building_id), None)
        if b is not None:
            self.world.player.x = (b.x + b.w / 2) * config.TILE_SIZE
            self.world.player.y = (b.y + b.h + 0.6) * config.TILE_SIZE
        self.world.player.sheet = self.player.sheet
        self.world._status_msg = f"Вы вышли: {self.interior.name}"
        self.world._status_timer = 2.0
        return self.world

    def _start_combat(self, encounter_id: str) -> Scene:
        from game.gameplay.encounters import ENCOUNTERS
        from game.scenes.combat_scene import CombatScene

        return CombatScene(self, ENCOUNTERS[encounter_id])

    def _maybe_house_wrath_on_exit(self) -> Optional[Scene]:
        """After the ritual, the house lashes out once when leaving any DH floor."""
        party = self.world.party
        if not self.interior.id.startswith("dh_"):
            return None
        if not party.flag("death_house_ritual_seen"):
            return None
        if party.flag("cleared_house_wrath"):
            return None
        self._msg = (
            "Гнев Дома: после ритуала особняк всегда обрушивает стражей у порога "
            "(оживший доспех и тень склепа). Это кульминация пролога, не случайный бой. "
            "Победа → Esc к Розе → «Мы знаем правду»."
        )
        self._msg_timer = 7.0
        party.set_flag("house_wrath_seen")
        return self._start_combat("house_wrath")

    def _remove_floor_item(self, obj) -> None:
        """Hide pickup visually and for interaction; persist across re-entry."""
        self.world.party.mark_looted(self.interior.id, obj.id)
        self.interior.objects = [o for o in self.interior.objects if o.id != obj.id]

    def _examine(self) -> Optional[Scene]:
        from game.gameplay.encounters import encounter_for_hazard

        tx, ty = self._tile()
        if self.interior.is_exit(tx, ty):
            wrath = self._maybe_house_wrath_on_exit()
            if wrath is not None:
                return wrath
            return self._exit_to_world()
        obj = self.interior.object_at(tx, ty, radius=1)
        if obj is None:
            self._msg = "Пусто."
            self._msg_timer = 1.5
            return None
        if obj.portal_to:
            if self.interior.id == "dh_floor1" and obj.portal_to == "dh_basement":
                # Basement is available early, but altar/ritual stages wait for attic truth
                if self.world.party.flag("found_children_truth"):
                    self.world.party.quests.set_stage("death_house", 3)
            if self.interior.id == "dh_floor2" and obj.portal_to == "dh_attic":
                if self.world.party.flag("read_durst_journal"):
                    self.world.party.quests.set_stage("death_house", 2)
            if obj.portal_to == "church_basement":
                self.world.party.quests.start("church_doru", 0)
                self.world.party.quests.set_stage("church_doru", 1)
            nxt = InteriorScene(self.world, obj.portal_to)
            nxt.player.sheet = self.player.sheet
            return nxt
        if obj.kind == "hazard":
            spec = encounter_for_hazard(obj.id)
            if spec is not None:
                if self.world.party.flag(spec.clear_flag):
                    self._msg = "Здесь уже никого нет. Только следы боя."
                    self._msg_timer = 2.5
                    return None
                return self._start_combat(spec.id)
        if obj.kind == "npc" and dialogue_id_for_npc(obj.id):
            from game.scenes.dialogue_ui import DialogueScene

            return DialogueScene(self, obj.id)
        if obj.kind == "item" and obj.item_id:
            ok, msg = self.world.party.inventory.add(obj.item_id, 1)
            # Always remove from the world once the player owns / already owned it.
            if ok or self.world.party.inventory.has(obj.item_id):
                self._remove_floor_item(obj)
                if ok:
                    from game.gameplay.items_catalog import get_item

                    notes = get_item(obj.item_id).notes.strip()
                    if notes:
                        msg = f"{msg} {notes}"
                    if obj.item_id == "durst_journal":
                        self.world.party.set_flag("read_durst_journal")
                        # Next: attic truth
                        self.world.party.quests.set_stage("death_house", 2)
                    elif obj.item_id == "rose_ribbon":
                        self.world.party.set_flag("found_children_truth")
                        # Next: basement altar
                        self.world.party.quests.set_stage("death_house", 3)
                    elif obj.item_id == "cult_mask":
                        self.world.party.set_flag("examined_cult_mask")
                        # Mask is supporting clue; don't skip attic/altar gates
                        if self.world.party.flag("read_durst_journal"):
                            self.world.party.quests.set_stage("death_house", 2)
                    elif obj.item_id == "kolyan_coffin":
                        self.world.party.set_flag("carrying_kolyan")
                        self.world.party.set_flag("took_coffin")
                        if not self.world.party.quests.is_active("bury_kolyan"):
                            self.world.party.quests.start("bury_kolyan", 0)
                        self.world.party.quests.set_stage("bury_kolyan", 1)
                        if self.world.party.quests.is_active("escort_ireena"):
                            self.world.party.quests.set_stage("escort_ireena", 2)
                else:
                    msg = f"{msg} Предмет убран с пола."
            self._msg = msg
            self._msg_timer = 8.0
            self._hud_scroll = 0
            refresh_narrator(
                self.world.party,
                location_id=self.world.campaign.location_id,
                interior_id=self.interior.id,
            )
            return None
        # Cemetery burial: coffin + plot (aligns quest text with E6)
        if obj.id == "grave_plot":
            return self._try_cemetery_burial()
        # Examining key story props advances understanding / gates
        if obj.id == "children_remains":
            self.world.party.set_flag("found_children_truth")
            self.world.party.quests.set_stage("death_house", 3)
            self._msg = (
                (obj.examine or obj.name)
                + " Правда чердака открыта. Дальше — подвал: алтарь культа, затем круг."
            )
            self._msg_timer = 8.0
            self._hud_scroll = 0
            refresh_narrator(
                self.world.party,
                location_id=self.world.campaign.location_id,
                interior_id=self.interior.id,
            )
            return None
        if obj.id == "cult_altar":
            self.world.party.set_flag("examined_cult_altar")
            self.world.party.quests.set_stage("death_house", 4)
            self._msg = (
                (obj.examine or obj.name)
                + " Алтарь узнан. Если дневник и чердак уже за плечами — склонитесь к кругу."
            )
            self._msg_timer = 8.0
            self._hud_scroll = 0
            refresh_narrator(
                self.world.party,
                location_id=self.world.campaign.location_id,
                interior_id=self.interior.id,
            )
            return None
        if obj.id == "walter_secret":
            self.world.party.set_flag("learned_walter_secret")
            self._msg = (
                (obj.examine or obj.name)
                + " Вальтера живым здесь не найти — тайна дома у алтаря и круга."
            )
            self._msg_timer = 6.0
            refresh_narrator(
                self.world.party,
                location_id=self.world.campaign.location_id,
                interior_id=self.interior.id,
            )
            return None
        refresh_narrator(
            self.world.party,
            location_id=self.world.campaign.location_id,
            interior_id=self.interior.id,
        )
        self._msg = obj.examine or obj.name
        self._msg_timer = 8.0
        self._hud_scroll = 0
        return None

    def _try_cemetery_burial(self) -> None:
        party = self.world.party
        if party.flag("kolyan_buried"):
            self._msg = "Здесь уже покоится Колян. Земля приняла своё."
            self._msg_timer = 3.5
            return None
        if not party.inventory.has("kolyan_coffin"):
            self._msg = (
                "Свободный участок для бургомистра. Сначала возьмите гроб у Ирины "
                "и поговорите с Донавичем — или принесите гроб сюда."
            )
            self._msg_timer = 5.0
            return None
        party.inventory.remove("kolyan_coffin", 1)
        party.set_flag("kolyan_buried")
        party.set_flag("carrying_kolyan", False)
        party.quests.complete("bury_kolyan")
        if party.quests.is_active("escort_ireena"):
            party.quests.set_stage("escort_ireena", 3)
        if not party.inventory.has("morninglord_symbol"):
            ok, grant = party.inventory.add("morninglord_symbol", 1)
            extra = f" {grant}" if ok else ""
        else:
            extra = ""
        self._msg = (
            "Вы опускаете гроб. Рассвет ещё далёк, но обряд свершён — Колян предан земле."
            + extra
        )
        self._msg_timer = 6.0
        refresh_narrator(
            party,
            location_id=self.world.campaign.location_id,
            interior_id=self.interior.id,
        )
        return None

    def _try_assault(self) -> Optional[Scene]:
        from game.gameplay.encounters import (
            assault_encounter_for_npc,
            is_plot_critical,
        )

        tx, ty = self._tile()
        obj = self.interior.object_at(tx, ty, radius=1)
        if obj is None or obj.kind != "npc":
            self._msg = "Рядом никого, на кого можно напасть."
            self._msg_timer = 2.0
            return None
        if is_plot_critical(obj.id):
            self._msg = f"{obj.name} важен для сюжета — нападать нельзя."
            self._msg_timer = 3.0
            return None
        spec = assault_encounter_for_npc(obj.id)
        if spec is None:
            self._msg = f"{obj.name} не желает драки (или бой ещё не готов)."
            self._msg_timer = 2.5
            return None
        if self.world.party.flag(spec.clear_flag):
            self._msg = f"{obj.name} уже не встанет."
            self._msg_timer = 2.0
            return None
        return self._start_combat(spec.id)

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
                keep, msg = self._journal.handle_key(
                    event.key, self.world.party, self.player.sheet
                )
                self._show_journal = keep
                if msg:
                    self._msg = msg
                    self._msg_timer = 4.0
                    self._hud_scroll = 0
                continue
            if event.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
                step = 48 if event.key == pygame.K_PAGEDOWN else -48
                self._hud_scroll = max(0, min(self._hud_max_scroll, self._hud_scroll + step))
                continue
            if event.key == pygame.K_ESCAPE:
                wrath = self._maybe_house_wrath_on_exit()
                if wrath is not None:
                    return wrath
                # Soft guidance: leaving the manor ≠ leaving the prologue location
                if not self.world.party.flag("death_house_escaped"):
                    if self.world.party.flag("death_house_ritual_seen"):
                        self.world._status_msg = (
                            "Вы на улице у дома. Поговорите с Розой: «Мы знаем правду» — "
                            "тогда туман откроет путь в деревню."
                        )
                    else:
                        self.world._status_msg = (
                            "Вы вышли из особняка, но пролог ещё не завершён: "
                            "подвал → ритуал → Роза. Esc в мире — пауза, не побег из долины."
                        )
                    self.world._status_timer = 6.0
                return self._exit_to_world()
            if event.key == pygame.K_e:
                return self._examine()
            if event.key == pygame.K_f:
                return self._try_assault()
        return None

    def update(self, dt: float) -> Optional[Scene]:
        if self._pending_combat:
            enc_id = self._pending_combat
            self._pending_combat = None
            return self._start_combat(enc_id)
        if self._pending_dialogue:
            from game.scenes.dialogue_ui import DialogueScene

            npc_id = self._pending_dialogue
            self._pending_dialogue = None
            return DialogueScene(self, npc_id)
        if self._show_journal:
            return None
        dt = min(dt, 1.0 / 20.0)
        keys = pygame.key.get_pressed()
        self.player.update(dt, keys, self.interior)
        self._update_camera()
        self.atmosphere.update(
            dt, width=config.WINDOW_WIDTH, height=config.WINDOW_HEIGHT
        )
        tick_narrator(self.world.party, dt)
        if self._msg_timer > 0:
            self._msg_timer = max(0.0, self._msg_timer - dt)
            if self._msg_timer <= 0:
                self._msg = ""
        return None

    def draw(self, surface: pygame.Surface) -> None:
        surface.fill((12, 10, 14))
        tx, ty = self._tile()
        self.interior.draw(
            surface, self.camera_x, self.camera_y, focus_tile=(tx, ty)
        )
        self.player.draw(surface, self.camera_x, self.camera_y)
        self.atmosphere.draw(
            surface, camera_x=self.camera_x, camera_y=self.camera_y
        )

        map_w, map_h = self.interior.pixel_size()
        anchors = compute_hud_anchors(
            map_w,
            map_h,
            self.camera_x,
            self.camera_y,
            window_w=surface.get_width(),
            window_h=surface.get_height(),
        )
        text_lines: list[tuple[str, tuple[int, int, int]]] = [
            (self.interior.name, (230, 220, 200)),
            ("WASD · E осмотр · F бой · J журнал · Esc наружу", config.COLOR_MUTED),
        ]
        obj = self.interior.object_at(tx, ty, radius=1)
        if self.interior.is_exit(tx, ty):
            text_lines.append(("E — выйти на улицу", (180, 200, 160)))
        elif obj is not None:
            if obj.portal_to:
                verb = "подняться/спуститься"
            elif obj.kind == "npc":
                verb = "говорить (F — напасть)"
            elif obj.kind == "hazard":
                verb = "бой"
            elif obj.kind == "item":
                verb = "взять"
            else:
                verb = "осмотреть"
            text_lines.append((f"E — {verb}: {obj.name}", (180, 160, 120)))
        if self._msg:
            text_lines.append((self._msg, (230, 210, 170)))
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
            if anchors.gutter in {"right", "overlay"} and self.world.party.companions
            else anchors.roster_y
        )
        draw_party_roster(
            surface,
            self.world.party,
            self.player.sheet,
            y=roster_y,
        )
        blit_text_panel(
            surface,
            self._font,
            [(self.world.party.inventory.summary_line(), (180, 180, 160))],
            x=anchors.inv_x,
            y=anchors.inv_y,
            max_width=anchors.inv_max_width,
        )

        draw_gm_bar(surface, self.world.party)

        if self._show_journal:
            self._journal.draw(
                surface, self.world.party, self.player.sheet, self._label
            )
