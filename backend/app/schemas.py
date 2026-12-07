from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class ScenarioRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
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
