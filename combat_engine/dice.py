"""Dice parsing and rolling for D&D 5e SRD MVP."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Sequence


_DICE_TOKEN = re.compile(r"(\d*)d(\d+)", re.IGNORECASE)
_MOD_TOKEN = re.compile(r"([+-]\d+)")


class RollMode(Enum):
    """d20 roll modes (advantage / disadvantage cancel if both apply)."""

    NORMAL = "normal"
    ADVANTAGE = "advantage"
    DISADVANTAGE = "disadvantage"


@dataclass(frozen=True)
class ParsedDice:
    """Parsed NdM[+K] expression."""

    count: int
    sides: int
    modifier: int = 0

    @property
    def expr(self) -> str:
        mod = f"{self.modifier:+d}" if self.modifier else ""
        return f"{self.count}d{self.sides}{mod}"


@dataclass
class RollResult:
    """Detailed outcome of a dice roll."""

    total: int
    faces: list[int] = field(default_factory=list)
    modifier: int = 0
    expression: str = ""
    mode: RollMode = RollMode.NORMAL
    d20_raw: int | None = None
    """Natural d20 face used for the check (if this was a d20 roll)."""
    all_d20: tuple[int, ...] = ()
    """All d20 faces when rolling with advantage/disadvantage."""
    is_crit: bool = False
    is_fumble: bool = False


class DiceRoller:
    """
    Parse and roll string formulas such as ``\"1d20+5\"``, ``\"2d6+3\"``, ``\"1d8\"``.

    Seeded ``random.Random`` can be injected for deterministic tests.
    """

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()

    def parse(self, expression: str) -> ParsedDice:
        """Parse a simple NdM[+/-K] expression into components."""
        expr = expression.replace(" ", "").lower()
        if not expr:
            raise ValueError("Empty dice expression")

        # Flat modifier only (e.g. "+3" or "5")
        if re.fullmatch(r"[+-]?\d+", expr):
            return ParsedDice(count=0, sides=0, modifier=int(expr))

        match = _DICE_TOKEN.search(expr)
        if not match:
            raise ValueError(f"Invalid dice expression: {expression!r}")
        count = int(match.group(1) or "1")
        sides = int(match.group(2))
        if count < 0 or sides < 1:
            raise ValueError(f"Invalid dice sizes in {expression!r}")

        remainder = expr[: match.start()] + expr[match.end() :]
        modifier = 0
        for mod in _MOD_TOKEN.finditer(remainder):
            modifier += int(mod.group(1))
        # Reject leftover junk
        cleaned = _MOD_TOKEN.sub("", remainder)
        if cleaned not in {"", "+"}:
            raise ValueError(f"Invalid dice expression: {expression!r}")
        return ParsedDice(count=count, sides=sides, modifier=modifier)

    def roll_die(self, sides: int) -> int:
        return self.rng.randint(1, sides)

    def roll(
        self,
        expression: str,
        *,
        mode: RollMode = RollMode.NORMAL,
        critical: bool = False,
    ) -> RollResult:
        """
        Roll ``expression``.

        For d20 checks use ``mode``. For damage, set ``critical=True`` to double
        the number of damage dice (flat modifiers are not doubled) per SRD.
        """
        parsed = self.parse(expression)
        # Advantage/disadvantage only meaningful for a single d20 check die
        is_d20_check = parsed.count == 1 and parsed.sides == 20 and not critical

        if is_d20_check and mode in (RollMode.ADVANTAGE, RollMode.DISADVANTAGE):
            a = self.roll_die(20)
            b = self.roll_die(20)
            raw = max(a, b) if mode is RollMode.ADVANTAGE else min(a, b)
            total = raw + parsed.modifier
            return RollResult(
                total=total,
                faces=[raw],
                modifier=parsed.modifier,
                expression=parsed.expr,
                mode=mode,
                d20_raw=raw,
                all_d20=(a, b),
                is_crit=raw == 20,
                is_fumble=raw == 1,
            )

        dice_count = parsed.count * (2 if critical else 1)
        faces = [self.roll_die(parsed.sides) for _ in range(dice_count)] if dice_count else []
        total = sum(faces) + parsed.modifier
        d20_raw = faces[0] if parsed.count == 1 and parsed.sides == 20 and dice_count == 1 else None
        return RollResult(
            total=total,
            faces=faces,
            modifier=parsed.modifier,
            expression=parsed.expr,
            mode=RollMode.NORMAL,
            d20_raw=d20_raw,
            all_d20=(d20_raw,) if d20_raw is not None else (),
            is_crit=d20_raw == 20 if d20_raw is not None else False,
            is_fumble=d20_raw == 1 if d20_raw is not None else False,
        )

    def resolve_mode(self, advantages: int = 0, disadvantages: int = 0) -> RollMode:
        """
        Collapse stacked advantage/disadvantage sources.

        Any advantage + any disadvantage → normal (SRD cancellation).
        """
        has_adv = advantages > 0
        has_dis = disadvantages > 0
        if has_adv and has_dis:
            return RollMode.NORMAL
        if has_adv:
            return RollMode.ADVANTAGE
        if has_dis:
            return RollMode.DISADVANTAGE
        return RollMode.NORMAL

    def roll_d20(
        self,
        modifier: int = 0,
        *,
        mode: RollMode = RollMode.NORMAL,
    ) -> RollResult:
        """Convenience: d20 + modifier with advantage support."""
        expr = f"1d20{modifier:+d}" if modifier else "1d20"
        if modifier == 0:
            expr = "1d20"
        elif modifier > 0:
            expr = f"1d20+{modifier}"
        else:
            expr = f"1d20{modifier}"
        return self.roll(expr, mode=mode)
