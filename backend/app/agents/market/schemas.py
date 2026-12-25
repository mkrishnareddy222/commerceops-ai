from typing import Any

from pydantic import BaseModel, Field


class MarketIntelligenceRequest(BaseModel):
    question: str = Field(min_length=2, max_length=20_000)


class MarketFinding(BaseModel):
    competitor: str
    market_segment: str
    observation: str
    source_label: str


class MarketStage(BaseModel):
    stage: str
    status: str


class MarketIntelligenceResponse(BaseModel):
    question: str
    research_plan: list[str] = Field(default_factory=list)
    findings: list[MarketFinding] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    reflections: list[str] = Field(default_factory=list)
    structured_summary: str = ""
    stages: list[MarketStage] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    grounded: bool = False
    refused: bool = False
    refusal_reason: str | None = None
