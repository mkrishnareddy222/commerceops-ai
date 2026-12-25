from typing import Any

from pydantic import BaseModel, Field


class AnalyticsQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=20_000)


class AnalyticsTable(BaseModel):
    table: str
    columns: list[str]


class AnalyticsQueryResponse(BaseModel):
    question: str
    sql: str = ""
    tables: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    summary: str = ""
    grounded: bool = False
    refused: bool = False
    refusal_reason: str | None = None
    generated_by: str = "deterministic"
