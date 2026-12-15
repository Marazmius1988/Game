"""
Place HUD panels in letterbox gutters so text stays off the playfield.

When a map is smaller than the window, empty margins (usually right/bottom)
become the preferred home for campaign info, prompts, and inventory.
"""

from __future__ import annotations

from dataclasses import dataclass

from game import config

# GM strip height in narrator.draw_gm_bar
GM_BAR_H = 96
# Prefer a gutter at least this wide before parking the main info column there
MIN_SIDE_GUTTER = 180
MIN_TOP_GUTTER = 72
MIN_BOTTOM_GUTTER = 36


@dataclass(frozen=True)
class HudAnchors:
    """Screen-space anchors for World / Interior HUD chrome."""

    # Playfield rect on screen (where the map is blitted)
    map_left: int
    map_top: int
    map_right: int
    map_bottom: int
    # Main info column (title, hints, prompts)
    info_x: int
    info_y: int
    info_max_width: int
    # Inventory / secondary strip
    inv_x: int
    inv_y: int
    inv_max_width: int
    # Party roster (companions); None → caller uses default top-right
    roster_x: int | None
    roster_y: int
    # Which gutter was chosen (debug / tests)
    gutter: str  # right | left | top | overlay


def map_screen_rect(
    map_w: int,
    map_h: int,
    camera_x: float,
    camera_y: float,
    *,
    window_w: int | None = None,
    window_h: int | None = None,
) -> tuple[int, int, int, int]:
    """Return (left, top, right, bottom) of the map on the window."""
    ww = window_w if window_w is not None else config.WINDOW_WIDTH
    wh = window_h if window_h is not None else config.WINDOW_HEIGHT
    ox = -int(camera_x)
    oy = -int(camera_y)
    left = max(0, ox)
    top = max(0, oy)
    right = min(ww, ox + map_w)
    bottom = min(wh, oy + map_h)
    return left, top, right, bottom


def compute_hud_anchors(
    map_w: int,
    map_h: int,
    camera_x: float,
    camera_y: float,
    *,
    window_w: int | None = None,
    window_h: int | None = None,
    gm_bar_h: int = GM_BAR_H,
) -> HudAnchors:
    ww = window_w if window_w is not None else config.WINDOW_WIDTH
    wh = window_h if window_h is not None else config.WINDOW_HEIGHT
    ml, mt, mr, mb = map_screen_rect(
        map_w, map_h, camera_x, camera_y, window_w=ww, window_h=wh
    )
    left_g = ml
    right_g = ww - mr
    top_g = mt
    bottom_g = max(0, wh - mb - gm_bar_h)

    pad = 10
    if right_g >= MIN_SIDE_GUTTER:
        gutter = "right"
        info_x = mr + pad
        info_y = max(pad, mt + 6)
        info_max = right_g - pad * 2
        roster_x = ww - pad  # draw_party_roster treats as right edge via width
        roster_y = info_y
        # Inventory under info column in the same gutter
        inv_x = info_x
        inv_y = wh - gm_bar_h - 44
        inv_max = info_max
        # If bottom gutter under map is larger, park inventory there instead
        if bottom_g >= MIN_BOTTOM_GUTTER + 20 and bottom_g > 48:
            inv_x = mr + pad
            inv_y = mb + 8
    elif left_g >= MIN_SIDE_GUTTER:
        gutter = "left"
        info_x = pad
        info_y = max(pad, mt + 6)
        info_max = left_g - pad * 2
        roster_x = None
        roster_y = pad
        inv_x = pad
        inv_y = wh - gm_bar_h - 44
        inv_max = info_max
        if bottom_g >= MIN_BOTTOM_GUTTER + 20:
            inv_y = mb + 8
    elif top_g >= MIN_TOP_GUTTER:
        gutter = "top"
        info_x = pad
        info_y = pad
        info_max = ww - pad * 2
        roster_x = None
        roster_y = pad
        inv_x = pad
        inv_y = wh - gm_bar_h - 44
        inv_max = min(420, ww // 2)
        if bottom_g >= MIN_BOTTOM_GUTTER:
            inv_y = mb + 8
            inv_x = ml + pad
            inv_max = max(160, mr - ml - pad * 2)
    else:
        # Full-bleed map: keep HUD readable in a narrow right overlay column
        gutter = "overlay"
        col_w = min(380, max(240, ww // 3))
        info_x = ww - col_w - pad
        info_y = pad
        info_max = col_w
        roster_x = None
        roster_y = pad
        inv_x = info_x
        inv_y = wh - gm_bar_h - 44
        inv_max = col_w

    return HudAnchors(
        map_left=ml,
        map_top=mt,
        map_right=mr,
        map_bottom=mb,
        info_x=info_x,
        info_y=info_y,
        info_max_width=max(120, info_max),
        inv_x=inv_x,
        inv_y=inv_y,
        inv_max_width=max(120, inv_max),
        roster_x=roster_x,
        roster_y=roster_y,
        gutter=gutter,
    )


def centered_camera(
    map_w: int,
    map_h: int,
    focus_x: float,
    focus_y: float,
    *,
    window_w: int | None = None,
    window_h: int | None = None,
    pin_left_for_hud: bool = True,
) -> tuple[float, float]:
    """
    Camera for small/large maps.

    When the map is narrower than the window, pin it to the **left** by default
    so the right letterbox stays wide enough for readable HUD text. Vertically
    center short maps. Large maps scroll around the focus point.
    """
    ww = window_w if window_w is not None else config.WINDOW_WIDTH
    wh = window_h if window_h is not None else config.WINDOW_HEIGHT
    if map_w <= ww:
        cam_x = 0.0 if pin_left_for_hud else (map_w - ww) / 2
    else:
        cam_x = focus_x - ww / 2
        cam_x = max(0.0, min(cam_x, map_w - ww))
    if map_h <= wh:
        cam_y = (map_h - wh) / 2
    else:
        cam_y = focus_y - wh / 2
        cam_y = max(0.0, min(cam_y, map_h - wh))
    return cam_x, cam_y
