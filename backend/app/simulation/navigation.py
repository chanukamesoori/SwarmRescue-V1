from collections import deque
from .models import Cell


def neighbors(cell: Cell, size: int):
    x, y = cell
    for nx, ny in ((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)):
        if 0 <= nx < size and 0 <= ny < size:
            yield nx, ny


def sensing_cells(cell: Cell, size: int):
    x, y = cell
    return [(nx, ny) for nx in range(max(0, x - 1), min(size, x + 2))
            for ny in range(max(0, y - 1), min(size, y + 2))]


def path_to_observation(start: Cell, targets: set[Cell], known: dict[Cell, str], size: int):
    """BFS to nearest sensing vantage. Unknown terrain is optimistically free.

    No world argument: the planner can only use this drone's own belief map.
    Returns None if no target is reachable; [] if already at a vantage.
    """
    vantage = {p for target in targets for p in sensing_cells(target, size)
               if known.get(p) != 'no_fly'}
    parents: dict[Cell, Cell | None] = {start: None}
    queue = deque([start])
    while queue:
        cell = queue.popleft()
        if cell in vantage:
            path = []
            while cell != start:
                path.append(cell)
                cell = parents[cell]
            return path[::-1]
        for nxt in neighbors(cell, size):
            if nxt not in parents and known.get(nxt) != 'no_fly':
                parents[nxt] = cell
                queue.append(nxt)
    return None
