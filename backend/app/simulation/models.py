from dataclasses import asdict, dataclass

Cell = tuple[int, int]


@dataclass(frozen=True)
class ScenarioConfig:
    seed: int = 42
    size: int = 30
    drone_count: int = 5
    survivor_count: int = 8
    obstacle_fraction: float = 0.1
    sector_rows: int = 3
    sector_cols: int = 3
    tick_ms: int = 300

    def __post_init__(self):
        if not 12 <= self.size <= 50:
            raise ValueError('Grid size must be between 12 and 50')
        if not 0 <= self.drone_count <= 12:
            raise ValueError('Drone count must be between 0 and 12')
        if not 0 <= self.survivor_count <= 50:
            raise ValueError('Survivor count must be between 0 and 50')
        if not 0 <= self.obstacle_fraction <= 0.35:
            raise ValueError('Obstacle fraction must be between 0 and 0.35')
        if not (1 <= self.sector_rows <= 5 and 1 <= self.sector_cols <= 5):
            raise ValueError('Sector dimensions must be between 1 and 5')
        if not 50 <= self.tick_ms <= 2000:
            raise ValueError('Tick duration must be between 50 and 2000 ms')

    def to_dict(self):
        return asdict(self)


def cell_records(known: dict[Cell, str]):
    return [{'x': x, 'y': y, 'terrain': terrain}
            for (x, y), terrain in sorted(known.items())]


def read_cells(records):
    return {(c['x'], c['y']): c['terrain'] for c in records}
