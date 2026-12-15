"""
Headless D&D 5e SRD combat engine (MVP).

Isolated from UI / pygame. Consume events from CombatEngine.event_log
or subscribe via EventBus.
"""

from combat_engine.dice import DiceRoller, RollMode, RollResult
from combat_engine.engine import CombatEngine, CombatResult, MovementError, OutOfRangeError
from combat_engine.events import EventBus
from combat_engine.grid import BattleGrid, chebyshev
from combat_engine.loader import (
    ContentLibrary,
    LoaderError,
    build_encounter,
    create_entity_from_template,
    load_actions,
    load_maps,
    load_templates,
)
from combat_engine.models import Ability, Action, ActionType, Condition, DamageType, Entity, Stats

__all__ = [
    "Ability",
    "Action",
    "ActionType",
    "BattleGrid",
    "CombatEngine",
    "CombatResult",
    "Condition",
    "ContentLibrary",
    "DamageType",
    "DiceRoller",
    "Entity",
    "EventBus",
    "LoaderError",
    "MovementError",
    "OutOfRangeError",
    "RollMode",
    "RollResult",
    "Stats",
    "build_encounter",
    "chebyshev",
    "create_entity_from_template",
    "load_actions",
    "load_maps",
    "load_templates",
]
