from collections import deque
from .agents import DroneAgent, SectorAgent
from .messages import Kind, MessageBus
from .models import ScenarioConfig, cell_records
from .world import World
from .environment_events import EventScheduler


class Simulation:
    def __init__(self, config: ScenarioConfig | None = None, *,
                 drone_type=DroneAgent, bus_type=MessageBus):
        self.config = config or ScenarioConfig()
        self.world = World(self.config)
        self.bus = bus_type()
        self.tick = 0
        self.events = EventScheduler()
        self.terrain_changed = {}
        self.drones = {f'D{i + 1:02}': drone_type(f'D{i + 1:02}', p, self.config.size)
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

    def schedule_event(self, event):
        return self.events.schedule(event, self.tick, self.world.size, self.drones, self.sectors)

    def sense_flood(self, drone):
        terrain, _ = self.world.observe(drone.position)
        fresh = self.world.flooded.intersection(terrain) - drone.known_flood
        if fresh:
            drone.known_flood.update(fresh)
            drone.reasoner.record(self.tick, 'observe', 'Floodwater observed; aerial cells remain traversable')
            self.bus.send(self.tick, drone.id, '*', Kind.INFORM_FLOOD,
                          {'cells': [list(c) for c in sorted(fresh)]})

    def synchronize(self, drone):
        # Re-transmit direct terrain evidence at its original observation tick.
        groups = {}
        for cell, rank in drone.beliefs.evidence.items():
            if rank[1]:
                groups.setdefault(rank[0], {})[cell] = drone.known_map[cell]
        for observed_tick, cells in sorted(groups.items()):
            self.bus.send(self.tick, drone.id, '*', Kind.INFORM_MAP,
                          {'cells': cell_records(cells), 'observed_tick': observed_tick})
        for cell in sorted(drone.seen_survivors):
            self.bus.send(self.tick, drone.id, '*', Kind.INFORM_SURVIVOR,
                          {'position': list(cell)})
        if drone.known_flood:
            self.bus.send(self.tick, drone.id, '*', Kind.INFORM_FLOOD,
                          {'cells': [list(c) for c in sorted(drone.known_flood)]})

    def apply_events(self):
        for event in self.events.due(self.tick):
            result = {**event, 'status': 'APPLIED'}
            kind = event['kind']
            if kind == 'BLOCK':
                cell = (event['x'], event['y'])
                if cell in {d.position for d in self.drones.values()} or cell in self.world.survivors:
                    result['status'] = 'REJECTED'
                    result['reason'] = 'Occupied cells and survivor cells cannot be blocked'
                else:
                    self.terrain_changed[cell] = self.tick
                    self.world.blocked.add(cell)
                    self.world.free.discard(cell)
            elif kind == 'FLOOD':
                x, y, radius = event['x'], event['y'], event['radius']
                self.world.flooded.update(c for c in self.world.cells
                                          if abs(c[0] - x) + abs(c[1] - y) <= radius)
            elif kind == 'SURVIVOR_REPORT':
                cell = (event['x'], event['y'])
                if cell not in self.world.free:
                    result['status'] = 'REJECTED'
                    result['reason'] = 'Survivor reports require accessible terrain'
                else:
                    self.world.survivors.add(cell)
                    self.bus.send(self.tick, 'SYSTEM', '*', Kind.INFORM_SURVIVOR,
                                  {'position': list(cell), 'source': 'Validated public report'})
            elif kind == 'PRIORITY':
                sector = self.sectors[event['sector']]
                sector.priority = event['priority']
                self.bus.send(self.tick, sector.id, '*', Kind.INFORM_PRIORITY,
                              {'sector': sector.id, 'priority': sector.priority})
            else:
                drone = self.drones[event['drone']]
                if kind == 'DISCONNECT':
                    drone.connected = False
                    self.bus.disconnected.add(drone.id)
                else:
                    drone.connected = True
                    self.bus.restore(drone.id, self.recipients)
                    # Peers reconcile their own direct evidence through the transport.
                    for peer in self.drones.values():
                        if peer.active and peer.connected:
                            self.synchronize(peer)
            self.events.log.append(result)

    def flush(self):
        self.bus.deliver(self.recipients)

    def step(self):
        self.tick += 1
        self.apply_events()
        self.flush()  # Sensor reports emitted at the end of the previous tick.
        for sector in self.sectors.values():
            sector.update(self.tick, self.bus)
        self.flush()  # Completion/release notices before the new auction.
        self.coordinate()
        for drone in self.drones.values():
            action = drone.choose_action(self.tick, self.bus)
            if action is not None:
                drone.movement_result(self.tick, action, self.world.legal_move(drone.position, action))
            if drone.active:
                drone.sense(*self.world.observe(drone.position), self.tick, self.bus)
                self.sense_flood(drone)
        # These reports stay pending until the next tick; no truth-fed completion.
        self.assert_invariants()
        self.record_metrics()

    def coordinate(self):
        available = any(d.active and d.assigned_sector is None for d in self.drones.values())
        for sector in self.sectors.values():
            sector.advertise(self.tick, self.bus, available and any(
                d.active and d.connected and d.assigned_sector is None for d in self.drones.values()))
        self.flush()  # Same-tick CFP phase.
        for drone in self.drones.values():
            drone.propose(self.tick, self.bus)
        self.flush()  # Same-tick proposal phase.
        for sector in self.sectors.values():
            sector.resolve(self.tick, self.bus)
        self.flush()  # Same-tick award phase.

    def disable(self, drone_id: str):
        if drone_id not in self.drones:
            raise KeyError(drone_id)
        drone = self.drones[drone_id]
        if not drone.active:
            return
        sector = drone.assigned_sector
        drone.stop(self.tick)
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
        cells = {}
        ranks = {}
        for drone in self.drones.values():
            for cell, terrain in drone.known_map.items():
                rank = drone.beliefs.evidence.get(cell, (-1, False, drone.id, 0))
                if rank > ranks.get(cell, (-2, False, '', 0)):
                    ranks[cell], cells[cell] = rank, terrain
        return cells

    @property
    def found(self):
        return set().union(*(d.seen_survivors for d in self.drones.values()))

    @property
    def terminal(self):
        return ((self.events.sequence > 0 and self.tick >= 10000) or
                not any(d.active for d in self.drones.values()) or
                (not self.events.pending and (not self.events.sequence or not self.bus.pending) and all(s.state in ('COMPLETE', 'UNREACHABLE') for s in self.sectors.values())))

    def metrics(self):
        return {'tick': self.tick, 'time_seconds': round(self.tick * self.config.tick_ms / 1000, 2),
                'current_coverage': round(100 * sum(
                    any(d.known_map.get(cell) == 'free' and d.beliefs.evidence.get(cell, (-1,))[0]
                        >= self.terrain_changed.get(cell, 0) for d in self.drones.values())
                    for cell in self.world.free) / len(self.world.free), 2),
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
            if drone.assigned_sector and drone.connected:
                assert self.sectors[drone.assigned_sector].owner == drone.id
            assert drone.position in self.world.free

    def snapshot(self, debug=False):
        data = {'version': 1, 'tick': self.tick, 'config': self.config.to_dict(),
                'terminal': self.terminal, 'base': list(self.world.base),
                'observed': cell_records(self.observed),
                'flooded': [list(c) for c in sorted(set().union(*(d.known_flood for d in self.drones.values())))],
                'environment': {'pending': len(self.events.pending),
                                'events': [{k: e[k] for k in ('id', 'tick', 'kind', 'status')}
                                           for e in self.events.log[-100:]]},
                'survivors': [list(p) for p in sorted(self.found)],
                'drones': [d.to_dict() for d in self.drones.values()],
                'sectors': [s.to_dict() for s in self.sectors.values()],
                'messages': [m.to_dict() for m in list(self.bus.log)[-300:]],
                'metrics': self.metrics(), 'history': list(self.history)[-300:]}
        if debug:
            data['truth'] = {**self.world.truth(), 'flooded': [list(c) for c in sorted(self.world.flooded)],
                             'event_schedule': list(self.events.pending), 'events': list(self.events.log)}
        return data

    def export(self):
        data = self.snapshot()
        data['event_schedule'] = list(self.events.pending)
        data['environment_events'] = list(self.events.log)
        data['messages'] = [m.to_dict() for m in self.bus.log]
        data['history'] = list(self.history)
        data['retention'] = {'message_limit': 4000, 'history_limit': 2000,
                             'total_messages': self.bus.count,
                             'messages_truncated': self.bus.count > len(self.bus.log)}
        return data
