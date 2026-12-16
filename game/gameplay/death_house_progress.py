"""Death House prologue gates: full exploration before escape."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from game.gameplay.party import PartyState

# Hard gates for ritual reveal and Rose farewell
REQUIRED_FOR_RITUAL = (
    "read_durst_journal",
    "found_children_truth",
    "examined_cult_altar",
)


def missing_ritual_flags(party: "PartyState") -> list[str]:
    return [f for f in REQUIRED_FOR_RITUAL if not party.flag(f)]


def can_complete_ritual(party: "PartyState") -> bool:
    return not missing_ritual_flags(party)


def can_tell_rose_truth(party: "PartyState") -> bool:
    return bool(party.flag("death_house_ritual_seen")) and can_complete_ritual(party)


def ritual_block_hint(party: "PartyState") -> str:
    missing = missing_ritual_flags(party)
    labels = {
        "read_durst_journal": "дневника на втором этаже",
        "found_children_truth": "правды на чердаке (уголок или лента)",
        "examined_cult_altar": "алтаря культа в подвале",
    }
    if not missing:
        return ""
    parts = [labels[f] for f in missing if f in labels]
    return "Круг молчит. Сначала нужно: " + ", ".join(parts) + "."


def rose_status_hint(party: "PartyState") -> str:
    if party.flag("death_house_ritual_seen") and can_tell_rose_truth(party):
        return (
            "«Вы видели круг… Теперь скажите нам правду — и туман отпустит к живым.»"
        )
    bits: list[str] = []
    if not party.flag("read_durst_journal"):
        bits.append("найдите дневник на втором этаже")
    if not party.flag("found_children_truth"):
        bits.append("поднимитесь на чердак")
    if not party.flag("examined_cult_altar"):
        bits.append("осмотрите алтарь в подвале")
    if not party.flag("death_house_ritual_seen"):
        bits.append("коснитесь круга, когда будете готовы")
    if not bits:
        bits.append("скажите нам правду")
    return "«Дом большой и злой. Вам ещё нужно: " + "; ".join(bits) + ".»"
