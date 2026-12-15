"""Tactical square grid for D&D 5e (1 cell = 5 feet, Chebyshev distance)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Sequence


Pos = tuple[int, int]

# 8-directional neighbors (Chebyshev / D&D diagonal = 1 cell)
_NEIGHBORS: tuple[Pos, ...] = (
    (-1, -1),
    (-1, 0),
    (-1, 1),
    (0, -1),
    (0, 1),
    (1, -1),
    (1, 0),
    (1, 1),
)


def chebyshev(a: Pos, b: Pos) -> int:
    """D&D 5e grid distance in cells."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def cells_on_line(start: Pos, end: Pos) -> list[Pos]:
    """Inclusive Bresenham line of grid cells from ``start`` to ``end``."""
    x0, y0 = start
    x1, y1 = end
    cells: list[Pos] = []
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    x, y = x0, y0
    while True:
        cells.append((x, y))
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        stepped = False
        if e2 > -dy:
            err -= dy
            x += sx
            stepped = True
        if e2 < dx:
            err += dx
            y += sy
            stepped = True
        if not stepped:
            break
    return cells


@dataclass
class BattleGrid:
    """
    Square battle map.

    Living creatures block cells for pathfinding / ending movement.
    ``obstacles`` are permanent walls/terrain.
    """

    width: int
    height: int
    obstacles: set[Pos] = field(default_factory=set)
    _occupancy: dict[str, Pos] = field(default_factory=dict)
    _cell_entity: dict[Pos, str] = field(default_factory=dict)

    def is_in_bounds(self, pos: Pos) -> bool:
        x, y = pos
        return 0 <= x < self.width and 0 <= y < self.height

    def is_obstacle(self, pos: Pos) -> bool:
        return pos in self.obstacles

    def is_occupied(self, pos: Pos, *, ignore_id: str | None = None) -> bool:
        eid = self._cell_entity.get(pos)
        if eid is None:
            return False
        if ignore_id is not None and eid == ignore_id:
            return False
        return True

    def is_walkable(self, pos: Pos, *, ignore_id: str | None = None) -> bool:
        """Cell can be entered / ended on (bounds, not wall, not occupied)."""
        if not self.is_in_bounds(pos):
            return False
        if self.is_obstacle(pos):
            return False
        if self.is_occupied(pos, ignore_id=ignore_id):
            return False
        return True

    def get_distance(self, pos1: Pos, pos2: Pos) -> int:
        return chebyshev(pos1, pos2)

    def get_cover_bonus(self, attacker_pos: Pos, target_pos: Pos) -> int:
        """
        Half cover (+2 AC) if an obstacle lies on the line of fire.

        Melee (Chebyshev ≤ 1) never gains cover from intervening cells.
        """
        if chebyshev(attacker_pos, target_pos) <= 1:
            return 0
        line = cells_on_line(attacker_pos, target_pos)
        for cell in line[1:-1]:
            if cell in self.obstacles:
                return 2
        return 0

    def place(self, entity_id: str, pos: Pos) -> None:
        if not self.is_in_bounds(pos):
            raise ValueError(f"Position {pos} out of bounds")
        if self.is_obstacle(pos):
            raise ValueError(f"Position {pos} is an obstacle")
        if self.is_occupied(pos, ignore_id=entity_id):
            raise ValueError(f"Position {pos} is occupied")
        old = self._occupancy.get(entity_id)
        if old is not None:
            self._cell_entity.pop(old, None)
        self._occupancy[entity_id] = pos
        self._cell_entity[pos] = entity_id

    def clear(self, entity_id: str) -> None:
        old = self._occupancy.pop(entity_id, None)
        if old is not None and self._cell_entity.get(old) == entity_id:
            del self._cell_entity[old]

    def position_of(self, entity_id: str) -> Pos | None:
        return self._occupancy.get(entity_id)

    def entity_at(self, pos: Pos) -> str | None:
        return self._cell_entity.get(pos)

    def find_path(self, start: Pos, end: Pos, *, mover_id: str | None = None) -> list[Pos]:
        """
        Shortest path start→end (inclusive) via BFS on 8 directions.

        Empty list if unreachable. Same cell → ``[start]``.
        """
        if not self.is_in_bounds(start) or not self.is_in_bounds(end):
            return []
        if start == end:
            return [start]
        if self.is_obstacle(end):
            return []
        if self.is_occupied(end, ignore_id=mover_id):
            return []

        queue: deque[Pos] = deque([start])
        came_from: dict[Pos, Pos | None] = {start: None}

        while queue:
            current = queue.popleft()
            if current == end:
                break
            for dx, dy in _NEIGHBORS:
                nxt = (current[0] + dx, current[1] + dy)
                if nxt in came_from:
                    continue
                if nxt == end:
                    if not self.is_in_bounds(nxt) or self.is_obstacle(nxt):
                        continue
                    if self.is_occupied(nxt, ignore_id=mover_id):
                        continue
                elif not self.is_walkable(nxt, ignore_id=mover_id):
                    continue
                came_from[nxt] = current
                queue.append(nxt)

        if end not in came_from:
            return []

        path: list[Pos] = []
        cur: Pos | None = end
        while cur is not None:
            path.append(cur)
            cur = came_from[cur]
        path.reverse()
        return path

    @staticmethod
    def path_cost(path: Sequence[Pos]) -> int:
        """Movement cells spent = steps along path."""
        if len(path) <= 1:
            return 0
        return len(path) - 1

    def render_ascii(
        self,
        *,
        labels: dict[Pos, str] | None = None,
        empty: str = ".",
        wall: str = "#",
    ) -> str:
        """Simple ASCII map; ``labels`` maps cell → single-char glyph."""
        labels = labels or {}
        rows: list[str] = []
        for y in range(self.height):
            cells: list[str] = []
            for x in range(self.width):
                pos = (x, y)
                if pos in self.obstacles:
                    cells.append(wall)
                elif pos in labels:
                    cells.append(labels[pos][:1])
                else:
                    cells.append(empty)
            rows.append("".join(cells))
        return "\n".join(rows)
