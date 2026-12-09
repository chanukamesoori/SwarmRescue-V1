"""Validated, tick-indexed environment commands. No random draws are needed."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class EnvironmentEvent(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    kind: Literal['FLOOD', 'BLOCK', 'SURVIVOR_REPORT', 'PRIORITY', 'DISCONNECT', 'RESTORE']
    tick: int = Field(ge=1, le=10000)
    x: int | None = Field(default=None, ge=0)
    y: int | None = Field(default=None, ge=0)
    sector: str | None = None
    drone: str | None = None
    priority: int | None = Field(default=None, ge=1, le=10)
    radius: int = Field(default=0, ge=0, le=5)

    @model_validator(mode='after')
    def required_fields(self):
        if self.kind in ('FLOOD', 'BLOCK', 'SURVIVOR_REPORT') and (self.x is None or self.y is None):
            raise ValueError('Cell events require x and y')
        if self.kind == 'PRIORITY' and (not self.sector or self.priority is None):
            raise ValueError('Priority events require sector and priority')
        if self.kind in ('DISCONNECT', 'RESTORE') and not self.drone:
            raise ValueError('Communication events require drone')
        return self


class EventScheduler:
    def __init__(self):
        self.pending = []
        self.log = []
        self.sequence = 0

    def schedule(self, event, now, size, drones, sectors):
        if event.tick <= now:
            raise ValueError('Schedule events at a future tick')
        if event.x is not None and (event.x >= size or event.y is None or event.y >= size):
            raise ValueError('Event cell is outside the map')
        if event.drone is not None and event.drone not in drones:
            raise ValueError('Unknown drone')
        if event.sector is not None and event.sector not in sectors:
            raise ValueError('Unknown sector')
        if len(self.pending) >= 1000:
            raise ValueError('At most 1000 pending events are supported')
        self.sequence += 1
        record = dict(id=self.sequence, **event.model_dump(exclude_none=True))
        self.pending.append(record)
        self.pending.sort(key=lambda e: (e['tick'], e['id']))
        return record

    def due(self, tick):
        due = [e for e in self.pending if e['tick'] == tick]
        self.pending = [e for e in self.pending if e['tick'] != tick]
        return due
