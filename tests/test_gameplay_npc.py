"""NPC dialogue memory, quests, unique grants, trade stock."""

from game.gameplay.dialogue import choose, start_dialogue
from game.gameplay.inventory import Inventory
from game.gameplay.party import PartyState
from game.gameplay.trade import buy, stock_left


def _pick(view, text_substr: str, party: PartyState):
    for i, ch in enumerate(view.choices):
        if text_substr in ch.text:
            return choose(view, i, party)
    raise AssertionError(f"choice with {text_substr!r} not found in {[c.text for c in view.choices]}")


def test_ismark_starts_quest_and_remembers():
    party = PartyState()
    view = start_dialogue("ismark", party)
    assert view is not None
    view = _pick(view, "поможем", party)
    assert party.quests.is_active("escort_ireena")
    assert party.remembered("ismark", "ismark_accepted")
    # reopen: accept hidden, status visible
    view2 = start_dialogue("ismark", party)
    texts = [c.text for c in view2.choices]
    assert not any("поможем" in t.lower() or "Принимаем" in t for t in texts)
    assert any("продвигается" in t for t in texts)


def test_unique_story_item_once():
    inv = Inventory()
    ok, _ = inv.add("blinsky_doll")
    assert ok
    ok2, msg = inv.add("blinsky_doll")
    assert not ok2
    assert "повторно" in msg
    assert inv.count("blinsky_doll") == 1


def test_mary_gives_doll_once():
    party = PartyState()
    view = start_dialogue("mad_mary_npc", party)
    view = _pick(view, "Мягко", party)
    assert party.inventory.has("blinsky_doll")
    assert party.quests.is_active("find_gertruda")
    view2 = start_dialogue("mad_mary_npc", party)
    texts = [c.text for c in view2.choices]
    assert not any("Мягко" in t for t in texts)
    assert any("кукле" in t for t in texts)


def test_burial_flow_reward_and_unique_symbol():
    party = PartyState()
    # accept escort
    v = start_dialogue("ismark", party)
    v = _pick(v, "поможем", party)
    # ireena trust + coffin
    v = start_dialogue("ireena", party)
    v = _pick(v, "Исмарк", party)
    v = _pick(v, "гроб", party)
    assert party.inventory.has("kolyan_coffin")
    assert party.quests.is_active("bury_kolyan")
    # donavich burial
    v = start_dialogue("donavich", party)
    v = _pick(v, "принесли", party)
    v = _pick(v, "похороны", party)
    assert party.flag("kolyan_buried")
    assert party.inventory.has("morninglord_symbol")
    assert not party.inventory.has("kolyan_coffin")
    assert party.quests.is_done("bury_kolyan")
    # symbol cannot be granted again
    ok, _ = party.inventory.add("morninglord_symbol")
    assert not ok
    # ismark reward after burial
    v = start_dialogue("ismark", party)
    before = party.inventory.copper
    v = _pick(v, "похоронили", party)
    assert party.inventory.copper == before + 500
    assert party.remembered("ismark", "ismark_reward")
    v2 = start_dialogue("ismark", party)
    assert not any("похоронили" in c.text for c in v2.choices)


def test_bildrath_finite_stock_arik_infinite():
    party = PartyState()
    party.inventory.copper = 100_000
    msg = buy(party, "bildrath", "shop_rations")
    assert "Куплено" in msg
    left = stock_left(party, "bildrath", "shop_rations", 30)
    assert left == 29
    # drain wine infinite
    for _ in range(5):
        assert "Куплено" in buy(party, "arik", "barovian_wine_cup")
    assert stock_left(party, "arik", "barovian_wine_cup", None) is None
    assert party.inventory.count("barovian_wine_cup") == 5


def test_shop_open_from_dialogue():
    party = PartyState()
    view = start_dialogue("bildrath_npc", party)
    view = _pick(view, "товары", party)
    assert view.ended
    assert view.open_shop == "bildrath"
    view = start_dialogue("arik", party)
    view = _pick(view, "Купить", party)
    assert view.open_shop == "arik"
