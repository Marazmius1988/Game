"""Barovia ch.3: Doru church basement branches + roadside encounters."""

from __future__ import annotations

import random

from game.characters.stats import AbilityScores, CharacterSheet
from game.gameplay.ability_checks import ability_check
from game.gameplay.dialogue import choose, start_dialogue
from game.gameplay import savegame
from game.gameplay.encounters import ENCOUNTERS
from game.gameplay.party import PartyState
from game.gameplay.road_encounters import (
    COOLDOWN_STEPS,
    STEPS_BETWEEN_ROLLS,
    encounter_spec,
    pick_road_encounter,
    tick_road_steps,
)
from game.campaign.state import CampaignState


def _sheet(*, cha: int = 10, wis: int = 10, dex: int = 10) -> CharacterSheet:
    return CharacterSheet(
        name="Герой",
        race_id="human",
        class_id="fighter",
        abilities=AbilityScores(str=12, dex=dex, con=12, int=10, wis=wis, cha=cha),
        hp=20,
        max_hp=20,
    )


def _pick(view, text_substr: str, party: PartyState, *, sheet=None, rng=None):
    for i, ch in enumerate(view.choices):
        if text_substr in ch.text:
            return choose(view, i, party, sheet=sheet, rng=rng)
    raise AssertionError(
        f"choice with {text_substr!r} not found in {[c.text for c in view.choices]}"
    )


class _SeqRng:
    """Deterministic stand-in for random.Random (randint / random / randrange)."""

    def __init__(self, ints: list[int] | None = None, floats: list[float] | None = None):
        self._ints = list(ints or [])
        self._floats = list(floats or [])

    def randint(self, a: int, b: int) -> int:
        assert self._ints, "no more ints"
        v = self._ints.pop(0)
        assert a <= v <= b
        return v

    def random(self) -> float:
        assert self._floats, "no more floats"
        return self._floats.pop(0)

    def randrange(self, n: int) -> int:
        assert self._ints, "no more ints"
        v = self._ints.pop(0)
        assert 0 <= v < n
        return v


# --- Doru dialogue -----------------------------------------------------------


def test_doru_fight_sets_pending_combat():
    party = PartyState()
    view = start_dialogue("doru", party)
    assert view is not None
    assert party.flag("doru_met")
    assert party.quests.is_active("church_doru")
    view = _pick(view, "Напасть", party)
    assert view.ended
    assert view.combat_encounter == "doru_combat"
    assert "doru_combat" in ENCOUNTERS
    assert ENCOUNTERS["doru_combat"].clear_flag == "doru_defeated"


def test_doru_lock_success_flags_and_quest():
    party = PartyState()
    sheet = _sheet(cha=18, wis=10)  # +4
    view = start_dialogue("doru", party)
    # d20=10 +4 = 14 >= 13
    view = _pick(view, "Успокоить", party, sheet=sheet, rng=_SeqRng(ints=[10]))
    assert party.flag("doru_locked")
    assert not party.flag("doru_defeated")
    assert party.quests.is_done("church_doru")
    assert party.xp >= 100
    assert view.combat_encounter is None
    assert "клетк" in view.text.lower() or "Засов" in view.text


def test_doru_lock_fail_leads_to_ambush_combat():
    party = PartyState()
    sheet = _sheet(cha=10, wis=10)  # +0
    view = start_dialogue("doru", party)
    # d20=5 +0 = 5 < 13
    view = _pick(view, "Успокоить", party, sheet=sheet, rng=_SeqRng(ints=[5]))
    assert not party.flag("doru_locked")
    assert "К бою" in view.choices[0].text
    view = _pick(view, "К бою", party)
    assert view.ended
    assert view.combat_encounter == "doru_combat"


def test_doru_retreat_leaves_quest_open():
    party = PartyState()
    view = start_dialogue("doru", party)
    view = _pick(view, "Отступить", party)
    assert "люк" in view.text.lower() or "лестниц" in view.text.lower() or "стоном" in view.text
    assert not party.flag("doru_defeated")
    assert not party.flag("doru_locked")
    assert party.quests.is_active("church_doru")
    assert view.combat_encounter is None


def test_donavich_reacts_to_doru_fate():
    party = PartyState()
    view = start_dialogue("donavich", party)
    assert any("крик" in c.text.lower() for c in view.choices)

    party.set_flag("doru_defeated")
    view = start_dialogue("donavich", party)
    texts = [c.text for c in view.choices]
    assert not any("крик" in t.lower() for t in texts)
    view = _pick(view, "О Дору", party)
    assert "мёртв" in view.text.lower() or "сын" in view.text.lower()

    party2 = PartyState()
    party2.set_flag("doru_locked")
    view2 = start_dialogue("donavich", party2)
    view2 = _pick(view2, "О Дору", party2)
    assert "заперл" in view2.text.lower() or "цеп" in view2.text.lower()


def test_doru_flags_persist_in_save(tmp_path, monkeypatch):
    monkeypatch.setattr(savegame.config, "SAVES_DIR", tmp_path)
    party = PartyState()
    party.set_flag("doru_defeated")
    party.set_flag("doru_met")
    party.quests.start("church_doru", 2)
    party.quests.complete("church_doru")
    party.road_steps = 7
    party.encounter_cooldown = 12
    sheet = _sheet()
    camp = CampaignState.new_game()
    savegame.save_game(
        3,
        campaign=camp,
        party=party,
        sheet=sheet,
        player_x=1.0,
        player_y=2.0,
        map_id="village_barovia",
    )
    data = savegame.load_game(3)
    assert data is not None
    loaded = data["party"]
    assert loaded.flag("doru_defeated")
    assert loaded.flag("doru_met")
    assert loaded.quests.is_done("church_doru")
    assert loaded.road_steps == 7
    assert loaded.encounter_cooldown == 12


# --- Road encounters ---------------------------------------------------------


def test_road_encounter_table_and_specs():
    ids = {e.id for e in __import__("game.gameplay.road_encounters", fromlist=["ROAD_ENCOUNTERS"]).ROAD_ENCOUNTERS}
    assert {"stray_wolves", "fog_zombies", "night_patrol"} <= ids
    for eid in ("stray_wolves", "fog_zombies", "night_patrol"):
        assert eid in ENCOUNTERS
        assert len(ENCOUNTERS[eid].monster_ids) >= 1


def test_tick_road_steps_fires_with_seeded_chance():
    party = PartyState()
    # 13 safe-ish increments: no roll yet
    for _ in range(STEPS_BETWEEN_ROLLS - 1):
        assert tick_road_steps(party, safe=False, rng=_SeqRng(floats=[0.0])) is None
    assert party.road_steps == STEPS_BETWEEN_ROLLS - 1
    # roll window: chance miss
    assert tick_road_steps(party, safe=False, rng=_SeqRng(floats=[0.99])) is None
    assert party.road_steps == 0
    # refill steps then hit
    for _ in range(STEPS_BETWEEN_ROLLS - 1):
        tick_road_steps(party, safe=False, rng=_SeqRng(floats=[0.0]))
    hit = tick_road_steps(
        party,
        safe=False,
        rng=_SeqRng(floats=[0.0], ints=[0]),  # chance hit + pick first weighted
    )
    assert hit is not None
    assert hit.id == "stray_wolves"
    assert party.encounter_cooldown == COOLDOWN_STEPS
    # cooldown blocks further rolls
    for _ in range(5):
        assert tick_road_steps(party, safe=False, rng=_SeqRng(floats=[0.0], ints=[0])) is None


def test_safe_zone_skips_road_ticks():
    party = PartyState()
    for _ in range(STEPS_BETWEEN_ROLLS + 5):
        assert tick_road_steps(party, safe=True, rng=_SeqRng(floats=[0.0], ints=[0])) is None
    assert party.road_steps == 0


def test_hide_in_fog_dex_check():
    sheet = _sheet(dex=18)  # +4
    ok = ability_check(sheet, "dex", 12, rng=_SeqRng(ints=[10]))
    assert ok.ok
    assert ok.total == 14
    fail = ability_check(_sheet(dex=10), "dex", 12, rng=_SeqRng(ints=[5]))
    assert not fail.ok


def test_encounter_event_hide_success_avoids_combat_logic():
    """Mirror EncounterEventScene choice 2 without pygame."""
    from game.gameplay.road_encounters import ROAD_ENCOUNTERS

    defn = ROAD_ENCOUNTERS[0]
    sheet = _sheet(dex=16)  # +3
    result = ability_check(sheet, "dex", 12, rng=_SeqRng(ints=[15]))
    assert result.ok
    # success → no CombatScene; spec still resolvable for fight path
    spec = encounter_spec(defn)
    assert spec.id == "stray_wolves"


def test_pick_road_encounter_weights_stable():
    # total weight 3+2+2=7; randrange 0 → wolves, 3 → zombies, 5 → patrol
    assert pick_road_encounter(_SeqRng(ints=[0])).id == "stray_wolves"
    assert pick_road_encounter(_SeqRng(ints=[3])).id == "fog_zombies"
    assert pick_road_encounter(_SeqRng(ints=[5])).id == "night_patrol"


def test_ability_check_cha_or_wis_picks_better():
    sheet = _sheet(cha=8, wis=16)  # cha -1, wis +3
    # force d20=12 → wis path 15 >= 13
    res = ability_check(sheet, "cha_or_wis", 13, rng=_SeqRng(ints=[12]))
    assert res.ok
    assert res.ability == "wis"
