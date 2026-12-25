from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agents.market.agent import market_intelligence_agent
from app.agents.market.schemas import (
    MarketIntelligenceRequest,
    MarketIntelligenceResponse,
)
from app.auth.dependencies import get_current_user
from app.chat.router import resolve_llm_client
from app.db.session import get_db
from app.models.auth import User

router = APIRouter(prefix="/api/v1/market", tags=["market intelligence agent"])


@router.post("/query", response_model=MarketIntelligenceResponse)
async def query(
    request: MarketIntelligenceRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MarketIntelligenceResponse:
    llm_client = resolve_llm_client(db, user.id)
    result = await market_intelligence_agent.answer(
        question=request.question,
        llm_client=llm_client,
    )
    return MarketIntelligenceResponse(**result)


@router.get("/samples")
def list_samples(
    user: User = Depends(get_current_user),
) -> dict:
    del user
    samples = market_intelligence_agent.list_samples()
    return {
        "sample_count": len(samples),
        "competitors": sorted({sample["competitor"] for sample in samples}),
        "segments": sorted({sample["market_segment"] for sample in samples}),
        "source_labels": sorted({sample["source_label"] for sample in samples}),
    }
