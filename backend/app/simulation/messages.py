from collections import deque
from dataclasses import dataclass
from enum import StrEnum
import json


class Kind(StrEnum):
    CFP = 'CFP'
    PROPOSE = 'PROPOSE'
    REFUSE = 'REFUSE'
    ACCEPT_PROPOSAL = 'ACCEPT_PROPOSAL'
    REJECT_PROPOSAL = 'REJECT_PROPOSAL'
    INFORM_MAP = 'INFORM_MAP'
    INFORM_SURVIVOR = 'INFORM_SURVIVOR'
    FAILURE = 'FAILURE'
    CANCEL_TASK = 'CANCEL_TASK'
    TASK_COMPLETE = 'TASK_COMPLETE'
    INFORM_PRIORITY = 'INFORM_PRIORITY'
    INFORM_FLOOD = 'INFORM_FLOOD'
    INFORM_STATUS = 'INFORM_STATUS'


@dataclass(frozen=True)
class Message:
    id: int
    tick: int
    sender: str
    recipient: str
    performative: Kind
    auction_id: str | None
    payload_json: str

    @property
    def payload(self):
        # A fresh decoded value prevents receivers from mutating the trace.
        return json.loads(self.payload_json)

    def to_dict(self):
        return {'id': self.id, 'tick': self.tick, 'sender': self.sender,
                'recipient': self.recipient, 'performative': self.performative.value,
                'auction_id': self.auction_id, 'payload': self.payload}


class MessageBus:
    def __init__(self):
        self.log: deque[Message] = deque(maxlen=4000)
        self.pending: deque[Message] = deque()
        self.count = 0
        self.disconnected = set()
        self.deferred = {}

    def send(self, tick, sender, recipient, kind, payload, auction_id=None):
        self.count += 1
        message = Message(self.count, tick, sender, recipient, Kind(kind), auction_id,
                          json.dumps(payload, sort_keys=True, separators=(',', ':')))
        self.log.append(message)
        self.pending.append(message)
        return message

    def deliver(self, recipients):
        """Deliver one explicit phase. Replies wait for the next phase flush."""
        batch = list(self.pending)
        self.pending.clear()
        for message in batch:
            for agent_id, agent in recipients.items():
                if agent_id != message.sender and message.recipient in ('*', agent_id):
                    if agent_id in self.disconnected or message.sender in self.disconnected:
                        if (agent_id in self.disconnected and message.sender not in self.disconnected and
                                message.performative in (Kind.ACCEPT_PROPOSAL, Kind.REJECT_PROPOSAL,
                                                     Kind.CANCEL_TASK, Kind.TASK_COMPLETE, Kind.FAILURE,
                                                     Kind.INFORM_PRIORITY, Kind.INFORM_SURVIVOR)):
                            self.deferred.setdefault(agent_id, []).append(message)
                        continue
                    agent.receive(message)

    def restore(self, agent_id, recipients):
        self.disconnected.discard(agent_id)
        for recipient in list(self.deferred):
            if recipient not in self.disconnected:
                for message in self.deferred.pop(recipient):
                    recipients[recipient].receive(message)
