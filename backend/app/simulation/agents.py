from collections import deque
from .messages import Kind, Message, MessageBus
from .models import Cell, cell_records, read_cells
from .navigation import path_to_observation


class DroneAgent:
    def __init__(self, agent_id: str, position: Cell, size: int):
        self.id = agent_id
        self.position = position
        self.size = size
        self.active = True
        self.status = 'IDLE'
        self.assigned_sector: str | None = None
        self.assigned_cells: set[Cell] = set()
        self.known_map: dict[Cell, str] = {}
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

    def receive(self, message: Message):
        if not self.active:
            return
        self.inbox.append(message)
        p = message.payload
        if message.performative == Kind.CFP:
            self.calls.append(message)
        elif message.performative == Kind.INFORM_MAP:
            self.known_map.update(read_cells(p['cells']))
        elif message.performative == Kind.INFORM_SURVIVOR:
            self.seen_survivors.add(tuple(p['position']))
        elif message.performative == Kind.ACCEPT_PROPOSAL:
            if self.pending_auction == message.auction_id and self.assigned_sector is None:
                self.assigned_sector = p['sector']
                self.assigned_cells = {tuple(c) for c in p['cells']}
                self.pending_auction = None
                self.status = 'TRAVELLING'
                self.decisions.append(f"Awarded {p['sector']}: {p['reason']}")
        elif message.performative == Kind.REJECT_PROPOSAL:
            if self.pending_auction == message.auction_id:
                self.pending_auction = None
                self.status = 'IDLE'
                self.decisions.append(f"Proposal rejected: {p['reason']}")
        elif message.performative in (Kind.TASK_COMPLETE, Kind.CANCEL_TASK):
            if self.assigned_sector == p['sector']:
                self.assigned_sector = None
                self.assigned_cells.clear()
                self.status = 'IDLE'
                self.intention = 'Task released; await a new auction'
                self.decisions.append(f"{p['sector']}: {p['reason']}")

    def evaluate(self, call: Message):
        p = call.payload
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
        if not self.active:
            return
        eligible = [m for m in calls if m.payload['deadline'] >= tick]
        best = None
        if self.assigned_sector is None and self.pending_auction is None and eligible:
            best = sorted(eligible, key=lambda m: (-self.evaluate(m)[0], m.sender))[0]
        for call in eligible:
            if call is best:
                utility, cost, reason = self.evaluate(call)
                self.last_utility, self.bid_reason = utility, reason
                self.pending_auction = call.auction_id
                self.status = 'BIDDING'
                self.decisions.append(f"Bid for {call.sender}: {reason}")
                bus.send(tick, self.id, call.sender, Kind.PROPOSE,
                         {'utility': utility, 'cost': cost, 'reason': reason}, call.auction_id)
            else:
                bus.send(tick, self.id, call.sender, Kind.REFUSE,
                         {'reason': 'Committed to a task' if self.assigned_sector else
                          'One proposal per round; another invitation has higher utility'},
                         call.auction_id)

    def choose_action(self, tick: int, bus: MessageBus):
        if not self.active or self.assigned_sector is None:
            return None
        targets = self.assigned_cells - self.known_map.keys()
        if not targets:
            self.intention = 'Survey observed; await sector completion acknowledgement'
            return None
        path = path_to_observation(self.position, targets, self.known_map, self.size)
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
        fresh = {p: value for p, value in terrain.items() if p not in self.sensed}
        self.known_map.update(terrain)
        self.sensed.update(terrain)
        self.seen_survivors.update(survivors)
        if fresh:
            bus.send(tick, self.id, '*', Kind.INFORM_MAP,
                     {'source': self.id, 'cells': cell_records(fresh)})
        for p in sorted(survivors - self.reported_survivors):
            bus.send(tick, self.id, '*', Kind.INFORM_SURVIVOR,
                     {'source': self.id, 'position': list(p)})
            self.decisions.append(f'Located survivor at {p}; shared observation')
        self.reported_survivors.update(survivors)
        # A snapshot is taken after movement and sensing. Describe the next
        # intention from these updated beliefs, not the move just completed.
        # Incoming reports may cause the agent to revise this plan next tick.
        if self.active and self.assigned_sector:
            targets = self.assigned_cells - self.known_map.keys()
            if not targets:
                self.intention = 'Survey observed; await sector completion acknowledgement'
            else:
                path = path_to_observation(self.position, targets, self.known_map, self.size)
                if path is None:
                    self.intention = 'Report no reachable sensing vantage on the next tick'
                elif path:
                    self.intention = f'Next planned step: {path[0]} to survey {self.assigned_sector}'
                else:
                    self.intention = 'Sense unknown cells in the current 3×3 footprint'

    def to_dict(self):
        return {'id': self.id, 'position': list(self.position), 'active': self.active,
                'status': self.status, 'assigned_sector': self.assigned_sector,
                'known_map': cell_records(self.known_map),
                'seen_survivors': [list(p) for p in sorted(self.seen_survivors)],
                'direct_observations': len(self.sensed), 'distance': self.distance,
                'trail': [list(p) for p in self.trail], 'intention': self.intention,
                'bid_reason': self.bid_reason, 'last_utility': self.last_utility,
                'decisions': list(self.decisions),
                'inbox': [m.to_dict() for m in self.inbox]}


class SectorAgent:
    def __init__(self, agent_id: str, cells: set[Cell], priority=1):
        self.id, self.cells, self.priority = agent_id, cells, priority
        self.center = (sum(c[0] for c in cells) / len(cells),
                       sum(c[1] for c in cells) / len(cells))
        self.known: dict[Cell, str] = {}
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
            self.known.update({cell: terrain for cell, terrain in read_cells(p['cells']).items()
                               if cell in self.cells})
        elif message.performative == Kind.PROPOSE:
            if self.state == 'AUCTION' and message.auction_id == self.auction_id:
                self.bids.append(message)
        elif message.performative == Kind.FAILURE and p.get('sector') == self.id:
            self.failures.append(message)
        elif message.performative == Kind.CANCEL_TASK and message.sender == self.owner:
            self.unreachable = message

    def update(self, tick: int, bus: MessageBus):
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
        if len(self.known) == len(self.cells) and self.state != 'COMPLETE':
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
                  'center': list(self.center), 'priority': self.priority, 'deadline': tick},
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
                      'reason': self.last_award, 'utility': bid.payload['utility']}, self.auction_id)
        if self.released_at is not None:
            self.recoveries.append({'sector': self.id, 'failed_tick': self.released_at,
                                    'assigned_tick': tick, 'steps': tick - self.released_at,
                                    'replacement': self.owner})
            self.released_at = None

    def to_dict(self):
        xs, ys = [p[0] for p in self.cells], [p[1] for p in self.cells]
        return {'id': self.id, 'owner': self.owner, 'state': self.state,
                'priority': self.priority, 'progress': len(self.known) / len(self.cells) * 100,
                'bounds': [min(xs), min(ys), max(xs) + 1, max(ys) + 1],
                'auction_id': self.auction_id, 'last_award': self.last_award,
                'bids': [{'drone': b.sender, **b.payload} for b in self.bids]}
