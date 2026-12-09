import random
from .models import Cell, ScenarioConfig
from .navigation import neighbors, sensing_cells


class World:
    """Truth storage and physical validation, never agent decision-making."""

    def __init__(self, config: ScenarioConfig):
        self.size = config.size
        self.flooded = set()
        rng = random.Random(config.seed)
        self.cells = {(x, y) for x in range(self.size) for y in range(self.size)}
        self.base = (self.size // 2, self.size - 2)
        protected = set(sensing_cells(self.base, self.size))
        self.blocked: set[Cell] = set()
        candidates = sorted(self.cells - protected)
        rng.shuffle(candidates)
        target = round(len(self.cells) * config.obstacle_fraction)
        for cell in candidates:
            if len(self.blocked) >= target:
                break
            blocked = self.blocked | {cell}
            free = self.cells - blocked
            reached = {self.base}
            frontier = [self.base]
            while frontier:
                for nxt in neighbors(frontier.pop(), self.size):
                    if nxt in free and nxt not in reached:
                        reached.add(nxt)
                        frontier.append(nxt)
            # Every cell must be observable from connected free space.
            if reached == free and all(any(p in free for p in sensing_cells(b, self.size))
                                       for b in blocked):
                self.blocked = blocked
        self.free = self.cells - self.blocked
        self.spawns = sorted(self.free, key=lambda p: (
            abs(p[0] - self.base[0]) + abs(p[1] - self.base[1]), p))[:config.drone_count]
        # Hidden survivor placement is independent of any agent decision.
        population = sorted(self.free - protected - set(self.spawns))
        self.survivors = set(rng.sample(population, config.survivor_count))

    def observe(self, position: Cell):
        footprint = sensing_cells(position, self.size)
        return ({p: 'no_fly' if p in self.blocked else 'free' for p in footprint},
                self.survivors.intersection(footprint))

    def legal_move(self, start: Cell, destination: Cell):
        return destination in self.free and destination in neighbors(start, self.size)

    def truth(self):
        return {'blocked': [list(p) for p in sorted(self.blocked)],
                'survivors': [list(p) for p in sorted(self.survivors)]}
