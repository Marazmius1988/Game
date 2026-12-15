"""Global settings. Prefer changing here over hardcoding in systems."""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
ASSETS_DIR = ROOT_DIR / "assets"
SAVES_DIR = ROOT_DIR / "saves"

WINDOW_TITLE = "Game"
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
FPS = 60

# Tile / camera (top-down)
TILE_SIZE = 32
PLAYER_SPEED = 120  # pixels per second

# Simplified D&D: ability score bounds and defaults
ABILITY_MIN = 3
ABILITY_MAX = 18
ABILITY_DEFAULT = 10
