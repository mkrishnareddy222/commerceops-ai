from pydantic import BaseModel, Field


class IntentRouteRequest(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)


class IntentRouteResponse(BaseModel):
    intent: str
    route: str
    confidence: float
    scores: dict[str, float]
