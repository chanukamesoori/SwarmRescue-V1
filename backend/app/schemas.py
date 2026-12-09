from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class ScenarioRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    strategy: Literal['independent', 'centralized', 'fixed', 'adaptive'] = 'fixed'
    seed: int = Field(default=42, ge=0, le=2**31 - 1)
    size: int = Field(default=30, ge=12, le=50)
    drone_count: int = Field(default=5, ge=0, le=12)
    survivor_count: int = Field(default=8, ge=0, le=50)
    obstacle_fraction: float = Field(default=0.1, ge=0, le=0.35)
    sector_rows: int = Field(default=3, ge=1, le=5)
    sector_cols: int = Field(default=3, ge=1, le=5)
    tick_ms: int = Field(default=300, ge=50, le=2000)


class StepRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    count: Literal[1, 10] = 1


class PlayRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    speed: Literal[1, 2, 4] = 1


class ExperimentRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    scenario: ScenarioRequest = Field(default_factory=lambda: ScenarioRequest(size=12))
    seeds: list[int] = Field(default_factory=lambda: [42, 43, 44], min_length=1, max_length=5)
    max_steps: int = Field(default=200, ge=1, le=1000)
    repetitions: int = Field(default=1, ge=1, le=2)
    environment: Literal['static', 'failure-and-flood'] = 'static'
