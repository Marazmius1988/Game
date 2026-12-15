"""Global settings. Prefer changing here over hardcoding in systems."""

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
ASSETS_DIR = ROOT_DIR / "assets"
SAVES_DIR = ROOT_DIR / "saves"

WINDOW_TITLE = "Проклятье Страда"
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
FPS = 60

# Tile / camera (top-down)
TILE_SIZE = 32
PLAYER_SPEED = 120  # pixels per second
# Interiors scale up so small rooms fill the window like outdoor maps.
INTERIOR_TILE_MAX = 80
INTERIOR_HUD_MARGIN_Y = 120


def fit_interior_tile_size(width: int, height: int) -> int:
    """Pick a tile size so the interior occupies most of the play area."""
    usable_w = max(1, WINDOW_WIDTH - 32)
    usable_h = max(1, WINDOW_HEIGHT - INTERIOR_HUD_MARGIN_Y)
    by_w = usable_w // max(1, width)
    by_h = usable_h // max(1, height)
    return max(TILE_SIZE, min(min(by_w, by_h), INTERIOR_TILE_MAX))

# Simplified D&D: ability score bounds and defaults
ABILITY_MIN = 3
ABILITY_MAX = 18
ABILITY_DEFAULT = 10

# Gothic UI
COLOR_BG = (12, 12, 16)
COLOR_FOG = (90, 100, 110)
COLOR_TEXT = (220, 214, 200)
COLOR_MUTED = (140, 138, 150)
COLOR_ACCENT = (160, 40, 48)
