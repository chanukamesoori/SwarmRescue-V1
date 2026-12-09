from collections import deque
from .messages import Kind, Message, MessageBus
from .models import Cell, cell_records, read_cells
from .bdi import Beliefs, Reasoner


class DroneAgent:
    def __init__(self, agent_id: str, position: Cell, size: int):
        self.id = agent_id
        self.position = position
        self.size = size
        self.active = True
        self.status = 'IDLE'
        self.assigned_sector: str | None = None
        self.assigned_cells: set[Cell] = set()
        self.beliefs = Beliefs()
        self.reasoner = Reasoner()
        self.reasoner.select(0, True, None)
        self.released_sectors = set()
        self.resurvey_since = None
        self.connected = True
        self.known_flood = set()
        self.sector_priorities = {}
        self.sensed: set[Cell] = set()
        self.seen_survivors: set[Cell] = set()
        self.reported_survivors: set[Cell] = set()
        self.inbox: deque[Message] = deque(maxlen=80)
        self.calls: list[Message] = []
        self.pending_auction: str | None = None
        self.distance = 0
        self.trail: deque[Cell] = deque([position], maxlen=100)
        self.intention = 'Await sector invitations'
        self.bid_reason = 'No proposal submitted yet'
        self.last_utility: float | None = None
        self.decisions: deque[str] = deque(maxlen=8)

    @property
    def known_map(self):
        return self.beliefs.terrain

    @known_map.setter
    def known_map(self, terrain):
        self.beliefs = Beliefs()
        self.beliefs.update(terrain, -1, self.id, True)
        self.reasoner.plan_key = None

    def search_targets(self):
        return {c for c in self.assigned_cells if c not in self.known_map or
                (self.resurvey_since is not None and
                 self.beliefs.evidence.get(c, (-1,))[0] < self.resurvey_since)}

    def movement_result(self, tick, action, accepted):
        if accepted:
            self.position = action
            self.distance += 1
            self.trail.append(action)
            reason = f'Moved to {action}'
        else:
            self.reasoner.plan_key = None
            reason = f'Move to {action} rejected; reobserve and replan'
            self.decisions.append(reason)
        self.reasoner.record(tick, 'act', reason)

    def stop(self, tick):
        self.active, self.status = False, 'DISABLED'
        self.intention = 'Disabled by operator; no further actions'
        self.assigned_sector = None
        self.assigned_cells.clear()
        self.pending_auction = None
        self.reasoner.select(tick, False, None)

    def receive(self, message: Message):
        if not self.active:
            return
        self.inbox.append(message)
        p = message.payload
        if message.performative == Kind.CFP:
            self.calls.append(message)
            if not p.get('recovery', False):
                self.released_sectors.discard(message.sender)
        elif message.performative == Kind.INFORM_MAP:
            self.beliefs.update(read_cells(p['cells']), p.get('observed_tick', message.tick), message.sender, False, message.id)
            self.reasoner.record(message.tick, 'update_beliefs', f'Map report from {message.sender}')
        elif message.performative == Kind.INFORM_FLOOD:
            self.known_flood.update(tuple(c) for c in p['cells'])
            self.reasoner.record(message.tick, 'update_beliefs', 'Received flood observation')
        elif message.performative == Kind.INFORM_PRIORITY:
            self.sector_priorities[p['sector']] = p['priority']
            self.reasoner.record(message.tick, 'reconsider', f"Sector {p['sector']} priority {p['priority']}")
        elif message.performative == Kind.FAILURE and p.get('sector'):
            self.released_sectors.add(p['sector'])
        elif message.performative == Kind.INFORM_SURVIVOR:
            self.seen_survivors.add(tuple(p['position']))
        elif message.performative == Kind.ACCEPT_PROPOSAL:
            if self.pending_auction == message.auction_id and self.assigned_sector is None:
                self.assigned_sector = p['sector']
                self.assigned_cells = {tuple(c) for c in p['cells']}
                self.resurvey_since = p.get('resurvey_since')
                self.pending_auction = None
                self.status = 'TRAVELLING'
                self.reasoner.select(message.tick, True, self.assigned_sector)
                self.decisions.append(f"Awarded {p['sector']}: {p['reason']}")
        elif message.performative == Kind.REJECT_PROPOSAL:
            if self.pending_auction == message.auction_id:
                self.pending_auction = None
                self.status = 'IDLE'
                self.reasoner.select(message.tick, True, None)
                self.decisions.append(f"Proposal rejected: {p['reason']}")
        elif message.performative in (Kind.TASK_COMPLETE, Kind.CANCEL_TASK):
            if message.performative == Kind.TASK_COMPLETE:
                self.released_sectors.discard(p['sector'])
            if self.assigned_sector == p['sector']:
                self.assigned_sector = None
                self.assigned_cells.clear()
                self.status = 'IDLE'
                self.reasoner.select(message.tick, self.active, None)
                self.intention = 'Task released; await a new auction'
                self.decisions.append(f"{p['sector']}: {p['reason']}")

    def evaluate(self, call: Message):
        p = call.payload
        self.sector_priorities[p.get('sector', call.sender)] = p['priority']
        cells = {tuple(c) for c in p['cells']}
        unknown_fraction = len(cells - self.known_map.keys()) / len(cells)
        cx, cy = p['center']
        cost = abs(self.position[0] - cx) + abs(self.position[1] - cy)
        utility = 30 * p['priority'] + 20 * unknown_fraction - 1.2 * cost
        reason = (f"Priority {p['priority']}; {unknown_fraction:.0%} unknown in my beliefs; "
                  f"estimated distance {cost:g}. Utility = {utility:.2f}")
        return utility, cost, reason

    def propose(self, tick: int, bus: MessageBus):
        calls, self.calls = self.calls, []
        if not self.active or not self.connected:
            return
        eligible = [m for m in calls if m.payload['deadline'] >= tick]
        best = None
        if self.assigned_sector is None and self.pending_auction is None and eligible:
            recovery_calls = [m for m in eligible if m.sender in self.released_sectors]
            preferred = min(eligible, key=lambda m: (-self.evaluate(m)[0], m.sender))
            recovery = min(recovery_calls, key=lambda m: (-self.evaluate(m)[0], m.sender),
                           default=None)
            goal = self.reasoner.select(tick, self.active, None,
                                        (recovery or preferred).sender, recovery is not None)
            if goal == 'ASSIST_PEER':
                best = recovery
            elif goal == 'EXPLORE':
                best = preferred
        for call in eligible:
            if call is best:
                utility, cost, reason = self.evaluate(call)
                if self.reasoner.commitment.goal == 'ASSIST_PEER':
                    reason = f'Recovery invitation prioritized. {reason}'
                self.last_utility, self.bid_reason = utility, reason
                self.pending_auction = call.auction_id
                self.status = 'BIDDING'
                self.decisions.append(f"Bid for {call.sender}: {reason}")
                bus.send(tick, self.id, call.sender, Kind.PROPOSE,
                         {'utility': utility, 'cost': cost, 'reason': reason}, call.auction_id)
            else:
                bus.send(tick, self.id, call.sender, Kind.REFUSE,
                         {'reason': 'Committed to a task' if self.assigned_sector else
                          'One proposal per round; another invitation has higher goal priority or utility'},
                         call.auction_id)

    def choose_action(self, tick: int, bus: MessageBus):
        if self.pending_auction:
            return None
        goal = self.reasoner.select(tick, self.active, self.assigned_sector)
        if goal != 'EXPLORE' or self.assigned_sector is None:
            return None
        targets = self.search_targets()
        if not targets:
            self.reasoner.plan(tick, self.position, targets, self.beliefs, self.size)
            self.intention = 'Survey observed; await sector completion acknowledgement'
            return None
        path = self.reasoner.plan(tick, self.position, targets, self.beliefs, self.size)
        if path is None:
            self.intention = 'No reachable sensing vantage; reporting inaccessible task'
            bus.send(tick, self.id, self.assigned_sector, Kind.CANCEL_TASK,
                     {'sector': self.assigned_sector, 'unreachable': True,
                      'reason': 'No reachable vantage in optimistic belief-map BFS'})
            return None
        if not path:
            self.intention = 'Sense unknown cells in the current 3×3 footprint'
            return None
        self.status = 'SEARCHING' if self.position in self.assigned_cells else 'TRAVELLING'
        self.intention = f'Move to {path[0]} to observe unknown cells in {self.assigned_sector}'
        return path[0]

    def sense(self, terrain, survivors, tick: int, bus: MessageBus):
        fresh = {p: value for p, value in terrain.items()
                 if p not in self.sensed or self.known_map.get(p) != value or
                 (self.resurvey_since is not None and self.beliefs.evidence.get(p, (-1,))[0] < self.resurvey_since)}
        self.reasoner.record(tick, 'observe', f'Sensed {len(terrain)} cells')
        self.beliefs.update(terrain, tick, self.id, True)
        self.reasoner.record(tick, 'update_beliefs', f'Terrain revision {self.beliefs.revision}')
        self.sensed.update(terrain)
        self.seen_survivors.update(survivors)
        if fresh:
            bus.send(tick, self.id, '*', Kind.INFORM_MAP,
                     {'source': self.id, 'cells': cell_records(fresh), 'observed_tick': tick})
        for p in sorted(survivors - self.reported_survivors):
            bus.send(tick, self.id, '*', Kind.INFORM_SURVIVOR,
                     {'source': self.id, 'position': list(p)})
            self.decisions.append(f'Located survivor at {p}; shared observation')
        self.reported_survivors.update(survivors)
        # A snapshot is taken after movement and sensing. Describe the next
        # intention from these updated beliefs, not the move just completed.
        # Incoming reports may cause the agent to revise this plan next tick.
        self.reasoner.select(tick, self.active, self.assigned_sector)
        self.reasoner.record(tick, 'reconsider', 'Check objective and route after sensing')
        if self.active and self.assigned_sector:
            targets = self.search_targets()
            if not targets:
                self.reasoner.plan(tick, self.position, targets, self.beliefs, self.size)
                self.intention = 'Survey observed; await sector completion acknowledgement'
            else:
                path = self.reasoner.plan(tick, self.position, targets, self.beliefs, self.size)
                if path is None:
                    self.intention = 'Report no reachable sensing vantage on the next tick'
                elif path:
                    self.intention = f'Next planned step: {path[0]} to survey {self.assigned_sector}'
                else:
                    self.intention = 'Sense unknown cells in the current 3×3 footprint'

    def to_dict(self):
        return {'id': self.id, 'position': list(self.position), 'active': self.active,
                'status': self.status, 'connected': self.connected,
                'known_flood': [list(c) for c in sorted(self.known_flood)],
                'sector_priorities': dict(self.sector_priorities), 'assigned_sector': self.assigned_sector,
                'known_map': cell_records(self.known_map),
                'seen_survivors': [list(p) for p in sorted(self.seen_survivors)],
                'direct_observations': len(self.sensed), 'distance': self.distance,
                'trail': [list(p) for p in self.trail], 'intention': self.intention,
                'bdi': self.reasoner.snapshot(self.beliefs),
                'bid_reason': self.bid_reason, 'last_utility': self.last_utility,
                'decisions': list(self.decisions),
                'inbox': [m.to_dict() for m in self.inbox]}


class SectorAgent:
    def __init__(self, agent_id: str, cells: set[Cell], priority=1):
        self.id, self.cells, self.priority = agent_id, cells, priority
        self.center = (sum(c[0] for c in cells) / len(cells),
                       sum(c[1] for c in cells) / len(cells))
        self.known: dict[Cell, str] = {}
        self.evidence = {}
        self.reopen = False
        self.resurvey_since = None
        self.owner: str | None = None
        self.state = 'OPEN'
        self.round = 0
        self.auction_id: str | None = None
        self.bids: list[Message] = []
        self.next_auction = 1
        self.failures: list[Message] = []
        self.unreachable: Message | None = None
        self.released_at: int | None = None
        self.recoveries: list[dict] = []
        self.last_award = 'Awaiting proposals'

    def receive(self, message: Message):
        p = message.payload
        if message.performative == Kind.INFORM_MAP:
            for cell, terrain in read_cells(p['cells']).items():
                rank = (p.get('observed_tick', message.tick), message.sender, message.id)
                if cell in self.cells and rank > self.evidence.get(cell, (-1, '', -1)):
                    changed = cell in self.known and self.known[cell] != terrain
                    self.known[cell] = terrain
                    self.evidence[cell] = rank
                    self.reopen = self.reopen or changed
                    if changed and self.state == 'COMPLETE':
                        self.resurvey_since = rank[0]
            # A changed route outside this sector can make an inaccessible task reachable.
            if self.state == 'UNREACHABLE':
                self.reopen = True
        elif message.performative == Kind.PROPOSE:
            if self.state == 'AUCTION' and message.auction_id == self.auction_id:
                self.bids.append(message)
        elif message.performative == Kind.FAILURE and p.get('sector') == self.id:
            self.failures.append(message)
        elif message.performative == Kind.CANCEL_TASK and message.sender == self.owner:
            self.unreachable = message

    def update(self, tick: int, bus: MessageBus):
        if self.reopen and self.state in ('UNREACHABLE', 'COMPLETE'):
            self.state = 'OPEN'
            self.next_auction = tick
        self.reopen = False
        for failure in self.failures:
            if self.owner == failure.payload['drone']:
                old_owner = self.owner
                self.owner = None
                self.state = 'OPEN'
                self.released_at = tick
                self.next_auction = tick + 1
                bus.send(tick, self.id, '*', Kind.CANCEL_TASK,
                         {'sector': self.id, 'reason': f'{old_owner} failed; task released'})
        self.failures.clear()
        if self.unreachable is not None:
            self.state, self.owner = 'UNREACHABLE', None
            bus.send(tick, self.id, '*', Kind.CANCEL_TASK,
                     {'sector': self.id, 'reason': self.unreachable.payload['reason']})
            self.unreachable = None
        if (len(self.known) == len(self.cells) and
                (self.resurvey_since is None or all(self.evidence.get(c, (-1,))[0] >= self.resurvey_since for c in self.cells))
                and self.state != 'COMPLETE'):
            self.state, self.owner = 'COMPLETE', None
            bus.send(tick, self.id, '*', Kind.TASK_COMPLETE,
                     {'sector': self.id, 'reason': 'Every sector cell has a reported observation'})

    def advertise(self, tick: int, bus: MessageBus, available: bool):
        if self.state != 'OPEN' or tick < self.next_auction or not available:
            return
        self.round += 1
        self.auction_id = f'{self.id}:{self.round}'
        self.state = 'AUCTION'
        self.bids.clear()
        bus.send(tick, self.id, '*', Kind.CFP,
                 {'sector': self.id, 'cells': [list(p) for p in sorted(self.cells)],
                  'center': list(self.center), 'priority': self.priority, 'deadline': tick,
                  **({'resurvey_since': self.resurvey_since} if self.resurvey_since is not None else {}),
                  **({'recovery': True} if self.released_at is not None else {})},
                 self.auction_id)

    def resolve(self, tick: int, bus: MessageBus):
        if self.state != 'AUCTION':
            return
        bids = sorted(self.bids, key=lambda m: (-m.payload['utility'], m.sender))
        if not bids:
            self.state = 'OPEN'
            self.next_auction = tick + 3
            return
        winner = bids[0]
        self.owner, self.state = winner.sender, 'ASSIGNED'
        self.last_award = f"{winner.sender} won with utility {winner.payload['utility']:.2f}"
        for bid in bids:
            accepted = bid is winner
            bus.send(tick, self.id, bid.sender,
                     Kind.ACCEPT_PROPOSAL if accepted else Kind.REJECT_PROPOSAL,
                     {'sector': self.id, 'cells': [list(p) for p in sorted(self.cells)] if accepted else [],
                      'reason': self.last_award, 'utility': bid.payload['utility'],
                      **({'resurvey_since': self.resurvey_since} if self.resurvey_since is not None else {})}, self.auction_id)
        if self.released_at is not None:
            self.recoveries.append({'sector': self.id, 'failed_tick': self.released_at,
                                    'assigned_tick': tick, 'steps': tick - self.released_at,
                                    'replacement': self.owner})
            self.released_at = None

    def to_dict(self):
        xs, ys = [p[0] for p in self.cells], [p[1] for p in self.cells]
        return {'id': self.id, 'owner': self.owner, 'state': self.state,
                'priority': self.priority, 'progress': sum(
                    self.resurvey_since is None or self.evidence.get(c, (-1,))[0] >= self.resurvey_since
                    for c in self.known) / len(self.cells) * 100,
                'bounds': [min(xs), min(ys), max(xs) + 1, max(ys) + 1],
                'auction_id': self.auction_id, 'last_award': self.last_award,
                'bids': [{'drone': b.sender, **b.payload} for b in self.bids]}
