#!/usr/bin/env python3
"""Visual tactical combat prototype (pygame UI over combat_engine)."""

from __future__ import annotations

import sys

from ui_pygame.controller import run_game


def main() -> int:
    run_game(rng_seed=42)
    return 0


if __name__ == "__main__":
    sys.exit(main())
