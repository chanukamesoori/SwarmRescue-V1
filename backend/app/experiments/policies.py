"""Experimental policies. Allocators receive reports and public task geometry."""
import json
from collections import Counter

from ..simulation.agents import DroneAgent
from ..simulation.bdi import Beliefs
from ..simulation.messages import Kind, MessageBus
from ..simulation.scheduler import Simulation

POLICIES = ('independent', 'centralized', 'fixed', 'adaptive')


class MeasuredBus(MessageBus):
    def __init__(self):
        super().__init__()
        self.bytes_sent = 0
        self.kinds = Counter()
        self.evidence = Beliefs()
        self.positions = {}

    def send(self, *args, **kwargs):
        message = super().send(*args, **kwargs)
        self.bytes_sent += len(json.dumps(message.to_dict(), sort_keys=True,
                                         separators=(',', ':')).encode())
        self.kinds[message.performative.value] += 1
        return message

    def receive(self, message):
        p = message.payload
        if message.performative == Kind.INFORM_MAP:
            cells = {(c['x'], c['y']): c['terrain'] for c in p['cells']}
            self.evidence.update(cells, p.get('observed_tick', message.tick), message.sender,
                                 False, message.id)
        elif message.performative == Kind.INFORM_STATUS:
            self.positions[message.sender] = tuple(p['position'])

    def deliver(self, recipients):
        # CENTRAL is an actual transport recipient, subject to sender interruptions.
        super().deliver({**recipients, 'CENTRAL': self})


class TelemetryDrone(DroneAgent):
    def sense(self, terrain, survivors, tick, bus):
        super().sense(terrain, survivors, tick, bus)
        bus.send(tick, self.id, 'CENTRAL', Kind.INFORM_STATUS,
                 {'position': list(self.position)})


class AdaptiveDrone(DroneAgent):
    def __init__(self, *args):
        super().__init__(*args)
        self.feedback = 0.0

    def evaluate(self, call):
        utility, cost, reason = super().evaluate(call)
        cells = {tuple(c) for c in call.payload['cells']}
        benefit = len(cells - self.known_map.keys()) / len(cells)
        adjustment = 10 * benefit + self.feedback - 0.4 * cost
        return utility + adjustment, cost, (
            f'{reason}. Adaptive adjustment {adjustment:.2f}: '
            f'10*unknown_fraction + feedback({self.feedback:.2f}) - 0.4*distance')

    def to_dict(self):
        return {**super().to_dict(), 'cooperation': {'feedback': self.feedback}}

    def receive(self, message):
        if self.active and message.payload.get('sector') == self.assigned_sector:
            if message.performative == Kind.TASK_COMPLETE:
                self.feedback = min(5.0, self.feedback + 0.5)
            elif message.performative == Kind.CANCEL_TASK:
                self.feedback = max(-5.0, self.feedback - 0.5)
        super().receive(message)


class CentralizedSimulation(Simulation):
    def coordinate(self):
        available = {d.id: d for d in self.drones.values()
                     if d.active and d.connected and d.assigned_sector is None}
        sectors = [s for s in self.sectors.values()
                   if s.state == 'OPEN' and self.tick >= s.next_auction]
        # Shared reports only, with the same optimistic distance heuristic as CNP.
        while available and sectors:
            options = []
            for sector in sectors:
                unknown = len(sector.cells - self.bus.evidence.terrain.keys()) / len(sector.cells)
                for drone_id in available:
                    position = self.bus.positions.get(drone_id)
                    if position is None:
                        continue
                    cost = sum(abs(a - b) for a, b in zip(position, sector.center))
                    utility = 30 * sector.priority + 20 * unknown - 1.2 * cost
                    options.append((-utility, sector.id, drone_id))
            if not options:
                break
            score, sector_id, drone_id = min(options)
            sector = self.sectors[sector_id]
            drone = available.pop(drone_id)
            sectors.remove(sector)
            sector.round += 1
            sector.auction_id = f'CENTRAL:{sector.id}:{sector.round}'
            sector.owner, sector.state = drone_id, 'ASSIGNED'
            if sector.released_at is not None:
                sector.recoveries.append(dict(sector=sector.id, failed_tick=sector.released_at,
                                              assigned_tick=self.tick, steps=self.tick-sector.released_at,
                                              replacement=drone_id))
                sector.released_at = None
            drone.pending_auction = sector.auction_id
            sector.last_award = f'Central greedy assignment, reported-map utility {-score:.2f}'
            self.bus.send(self.tick, 'CENTRAL', drone_id, Kind.ACCEPT_PROPOSAL,
                          {'sector': sector.id, 'cells': [list(c) for c in sorted(sector.cells)],
                           'resurvey_since': sector.resurvey_since, 'reason': sector.last_award},
                          sector.auction_id)
        self.flush()


class IndependentBus(MeasuredBus):
    def send(self, tick, sender, recipient, kind, payload, auction_id=None):
        # Internal sector observer notices are not transmitted. Public event reports
        # still enter through the same transport as in every other condition.
        if sender.startswith('D') or kind in (Kind.TASK_COMPLETE, Kind.CANCEL_TASK):
            return None
        return super().send(tick, sender, recipient, kind, payload, auction_id)


class IndependentDrone(DroneAgent):
    def choose_action(self, tick, bus):
        if self.assigned_sector and not self.search_targets():
            self.local_states[self.assigned_sector] = 'COMPLETE'
            self.assigned_sector = None
            self.status = 'IDLE'
            self.assigned_cells = set()
        if self.active and self.assigned_sector is None:
            for sector, cells in self.local_tasks:
                if self.local_states[sector] == 'OPEN':
                    self.assigned_sector, self.assigned_cells = sector, cells
                    self.reasoner.record(tick, 'select_intention', 'Independent fixed sector partition')
                    break
        action = super().choose_action(tick, bus)
        if self.assigned_sector and self.reasoner.commitment.path is None:
            self.local_states[self.assigned_sector] = 'UNREACHABLE'
            self.assigned_sector = None
            self.status = 'IDLE'
            self.assigned_cells = set()
        return action


class IndependentSimulation(Simulation):
    def __init__(self, config):
        super().__init__(config, drone_type=IndependentDrone, bus_type=IndependentBus)
        for index, drone in enumerate(self.drones.values()):
            drone.local_tasks = [(s.id, s.cells) for j, s in enumerate(self.sectors.values())
                                 if j % len(self.drones) == index]
            drone.local_states = {sector: 'OPEN' for sector, _ in drone.local_tasks}

    def coordinate(self):
        # Reflect locally selected objectives for the read-only ownership observer.
        for sector in self.sectors.values():
            sector.owner = None
        for drone in self.drones.values():
            if drone.active and drone.assigned_sector:
                self.sectors[drone.assigned_sector].owner = drone.id
        # Agent selection happens in choose_action, so ownership is mirrored after sensing.

    def assert_invariants(self):
        for drone in self.drones.values():
            for sector_id, _ in drone.local_tasks:
                sector = self.sectors[sector_id]
                sector.known = {cell: drone.known_map[cell] for cell in sector.cells if cell in drone.known_map}
                sector.evidence = {cell: (drone.beliefs.evidence.get(cell, (-1,))[0], drone.id, 0)
                                   for cell in sector.known}
                sector.state = drone.local_states[sector_id]
                sector.owner = None
            if drone.active and drone.assigned_sector:
                sector = self.sectors[drone.assigned_sector]
                sector.owner, sector.state = drone.id, 'ASSIGNED'
        super().assert_invariants()


def create_simulation(policy, config):
    if policy == 'independent':
        return IndependentSimulation(config)
    if policy == 'centralized':
        return CentralizedSimulation(config, drone_type=TelemetryDrone, bus_type=MeasuredBus)
    if policy == 'adaptive':
        return Simulation(config, drone_type=AdaptiveDrone, bus_type=MeasuredBus)
    if policy == 'fixed':
        return Simulation(config, bus_type=MeasuredBus)
    raise ValueError(f'Unknown policy {policy}')
