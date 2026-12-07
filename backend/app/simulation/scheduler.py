from collections import deque
from .agents import DroneAgent, SectorAgent
from .messages import Kind, MessageBus
from .models import ScenarioConfig, cell_records
from .world import World


class Simulation:
    def __init__(self, config: ScenarioConfig | None = None):
        self.config = config or ScenarioConfig()
        self.world = World(self.config)
        self.bus = MessageBus()
        self.tick = 0
        self.drones = {f'D{i + 1:02}': DroneAgent(f'D{i + 1:02}', p, self.config.size)
                       for i, p in enumerate(self.world.spawns)}
        self.sectors = {}
        for row in range(self.config.sector_rows):
            for col in range(self.config.sector_cols):
                sector_id = f'S{row * self.config.sector_cols + col + 1:02}'
                cells = {(x, y)
                         for x in range(col * self.config.size // self.config.sector_cols,
                                        (col + 1) * self.config.size // self.config.sector_cols)
                         for y in range(row * self.config.size // self.config.sector_rows,
                                        (row + 1) * self.config.size // self.config.sector_rows)}
                self.sectors[sector_id] = SectorAgent(sector_id, cells)
        self.recipients = {**self.drones, **self.sectors}
        self.history = deque(maxlen=2000)
        for drone in self.drones.values():
            drone.sense(*self.world.observe(drone.position), self.tick, self.bus)
        # Initial sensing is local. Reports are delivered at tick 1.
        self.record_metrics()

    def flush(self):
        self.bus.deliver(self.recipients)

    def step(self):
        self.tick += 1
        self.flush()  # Sensor reports emitted at the end of the previous tick.
        for sector in self.sectors.values():
            sector.update(self.tick, self.bus)
        self.flush()  # Completion/release notices before the new auction.
        available = any(d.active and d.assigned_sector is None for d in self.drones.values())
        for sector in self.sectors.values():
            sector.advertise(self.tick, self.bus, available)
        self.flush()  # Same-tick CFP phase.
        for drone in self.drones.values():
            drone.propose(self.tick, self.bus)
        self.flush()  # Same-tick proposal phase.
        for sector in self.sectors.values():
            sector.resolve(self.tick, self.bus)
        self.flush()  # Same-tick award phase.
        for drone in self.drones.values():
            action = drone.choose_action(self.tick, self.bus)
            if action is not None:
                if self.world.legal_move(drone.position, action):
                    drone.position = action
                    drone.distance += 1
                    drone.trail.append(action)
                else:
                    drone.decisions.append(f'Move to {action} rejected; reobserve and replan')
            if drone.active:
                drone.sense(*self.world.observe(drone.position), self.tick, self.bus)
        # These reports stay pending until the next tick; no truth-fed completion.
        self.assert_invariants()
        self.record_metrics()

    def disable(self, drone_id: str):
        if drone_id not in self.drones:
            raise KeyError(drone_id)
        drone = self.drones[drone_id]
        if not drone.active:
            return
        sector = drone.assigned_sector
        drone.active, drone.status = False, 'DISABLED'
        drone.intention = 'Disabled by operator; no further actions'
        drone.assigned_sector = None
        drone.assigned_cells.clear()
        drone.pending_auction = None
        self.bus.send(self.tick, 'SYSTEM', '*', Kind.FAILURE,
                      {'drone': drone_id, 'sector': sector, 'reason': 'Operator-injected failure'})
        # Failure is an atomic command: deliver queued observations and release now.
        self.flush()
        for sector_agent in self.sectors.values():
            sector_agent.update(self.tick, self.bus)
        self.flush()
        self.assert_invariants()
        self.record_metrics()

    @property
    def observed(self):
        return {p: terrain for drone in self.drones.values() for p, terrain in drone.known_map.items()}

    @property
    def found(self):
        return set().union(*(d.seen_survivors for d in self.drones.values()))

    @property
    def terminal(self):
        return (not any(d.active for d in self.drones.values()) or
                all(s.state in ('COMPLETE', 'UNREACHABLE') for s in self.sectors.values()))

    def metrics(self):
        return {'tick': self.tick, 'time_seconds': round(self.tick * self.config.tick_ms / 1000, 2),
                'coverage': round(100 * len(self.observed.keys() & self.world.free) / len(self.world.free), 2),
                'survivors_found': len(self.found), 'survivors_total': len(self.world.survivors),
                'active_agents': sum(d.active for d in self.drones.values()),
                'sectors_complete': sum(s.state == 'COMPLETE' for s in self.sectors.values()),
                'sectors_total': len(self.sectors),
                'distance': sum(d.distance for d in self.drones.values()),
                'messages': self.bus.count,
                'recoveries': sorted([r for s in self.sectors.values() for r in s.recoveries],
                                     key=lambda r: (r['assigned_tick'], r['sector']))}

    def record_metrics(self):
        metric = self.metrics()
        if self.history and self.history[-1]['tick'] == self.tick:
            self.history[-1] = metric
        else:
            self.history.append(metric)

    def assert_invariants(self):
        owners = [s.owner for s in self.sectors.values() if s.owner]
        assert len(owners) == len(set(owners)), 'A drone owns multiple sectors'
        for sector in self.sectors.values():
            if sector.owner:
                drone = self.drones[sector.owner]
                assert drone.active and drone.assigned_sector == sector.id
        for drone in self.drones.values():
            if drone.assigned_sector:
                assert self.sectors[drone.assigned_sector].owner == drone.id
            assert drone.position in self.world.free

    def snapshot(self, debug=False):
        data = {'version': 1, 'tick': self.tick, 'config': self.config.to_dict(),
                'terminal': self.terminal, 'base': list(self.world.base),
                'observed': cell_records(self.observed),
                'survivors': [list(p) for p in sorted(self.found)],
                'drones': [d.to_dict() for d in self.drones.values()],
                'sectors': [s.to_dict() for s in self.sectors.values()],
                'messages': [m.to_dict() for m in list(self.bus.log)[-300:]],
                'metrics': self.metrics(), 'history': list(self.history)[-300:]}
        if debug:
            data['truth'] = self.world.truth()
        return data

    def export(self):
        data = self.snapshot()
        data['messages'] = [m.to_dict() for m in self.bus.log]
        data['history'] = list(self.history)
        data['retention'] = {'message_limit': 4000, 'history_limit': 2000,
                             'total_messages': self.bus.count,
                             'messages_truncated': self.bus.count > len(self.bus.log)}
        return data
