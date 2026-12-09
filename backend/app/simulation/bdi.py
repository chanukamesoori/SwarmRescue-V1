"""Private drone reasoning. Inputs are perceptions, contract messages and position."""
from collections import deque
from dataclasses import asdict, dataclass, field

from .models import Cell
from .navigation import path_to_observation


class Beliefs:
    def __init__(self):
        self.terrain: dict[Cell, str] = {}
        self.evidence = {}
        self.revision = 0
        self.conflicts = deque(maxlen=8)

    def update(self, cells, tick, source, direct, sequence=0):
        rank = (tick, direct, source, sequence)
        for cell, value in cells.items():
            previous = self.evidence.get(cell)
            accepted = previous is None or rank > previous
            old = self.terrain.get(cell)
            if old is not None and old != value:
                self.conflicts.append(dict(cell=list(cell), previous=old, incoming=value,
                                           source=source, tick=tick, accepted=accepted))
            if accepted:
                self.evidence[cell] = rank
                if old != value:
                    self.terrain[cell] = value
                    self.revision += 1


@dataclass(frozen=True)
class Goal:
    name: str
    priority: int
    eligible: bool
    reason: str


@dataclass
class Commitment:
    id: int
    goal: str
    sector: str | None
    since: int
    reason: str
    path: list[Cell] | None = field(default_factory=list)


class Reasoner:
    def __init__(self):
        self.goals = []
        self.commitment = None
        self.plan_key = None
        self.trace = deque(maxlen=14)
        self.cause = 'Awaiting first perceptions'

    def record(self, tick, stage, reason):
        self.trace.append(dict(tick=tick, stage=stage, reason=reason))

    def select(self, tick, active, assignment, invitation=None, recovery=False):
        sector = assignment or invitation
        self.goals = [
            Goal('EXPLORE', 100 if assignment else 40, active and bool(sector),
                 'Honor the awarded contract' if assignment else 'Seek a survey contract'),
            Goal('ASSIST_PEER', 70, active and bool(invitation) and recovery,
                 'Bid on a released sector when invited'),
            Goal('PRESERVE_AVAILABILITY', 10, True,
                 'Await eligible work' if active else 'Disabled; cease actions'),
        ]
        goal = max((g for g in self.goals if g.eligible), key=lambda g: g.priority)
        target = sector if goal.name != 'PRESERVE_AVAILABILITY' else None
        current = self.commitment
        self.record(tick, 'evaluate_goals', goal.reason)
        if current is None or (current.goal, current.sector, current.reason) != (goal.name, target, goal.reason):
            self.commitment = Commitment(current.id + 1 if current else 1, goal.name,
                                         target, tick, goal.reason)
            self.plan_key = None
            self.cause = goal.reason
        self.record(tick, 'select_intention', self.commitment.reason)
        return goal.name

    def plan(self, tick, position, targets, beliefs, size):
        key = (position, beliefs.revision, frozenset(targets))
        if self.plan_key != key:
            previous = self.commitment.path
            path = path_to_observation(position, targets, beliefs.terrain, size) if targets else []
            self.commitment.path = path
            self.plan_key = key
            if previous != path:
                self.cause = 'Replanned from current position, remaining targets and revised terrain'
            self.record(tick, 'plan', self.cause)
        return self.commitment.path

    def snapshot(self, beliefs):
        return dict(belief_revision=beliefs.revision, conflicts=list(beliefs.conflicts),
                    goals=[asdict(g) for g in self.goals], intention=asdict(self.commitment),
                    reconsideration=self.cause, cycle=list(self.trace))
