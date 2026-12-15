"""Unit tests for dice / ability math — keep combat math covered."""

from game.core.dice import ability_modifier, d20_check, parse_dice, roll_expr
from game.combat.rules import attack_roll, proficiency_bonus


def test_ability_modifier():
    assert ability_modifier(10) == 0
    assert ability_modifier(14) == 2
    assert ability_modifier(7) == -2


def test_parse_dice():
    assert parse_dice("2d6+3") == (2, 6, 3)
    assert parse_dice("d8") == (1, 8, 0)


def test_roll_expr_bounds():
    for _ in range(50):
        value = roll_expr("1d4+1")
        assert 2 <= value <= 5


def test_d20_check_structure():
    result = d20_check(modifier=2, dc=10)
    assert "success" in result and "raw" in result
    assert 1 <= result["raw"] <= 20


def test_attack_and_proficiency():
    assert proficiency_bonus(1) == 2
    assert proficiency_bonus(5) == 3
    hit = attack_roll(attack_bonus=100, armor_class=10)
    assert hit["hit"] is True
