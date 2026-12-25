from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agents.analytics.agent import ALLOWED_TABLE_COLUMNS, analytics_agent
from app.agents.analytics.schemas import (
    AnalyticsQueryRequest,
    AnalyticsQueryResponse,
    AnalyticsTable,
)
from app.auth.dependencies import get_current_user
from app.chat.router import resolve_llm_client
from app.db.session import get_db
from app.models.auth import User

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics agent"])


@router.get("/tables", response_model=list[AnalyticsTable])
def list_approved_tables(
    user: User = Depends(get_current_user),
) -> list[AnalyticsTable]:
    del user
    return [
        AnalyticsTable(table=table, columns=list(columns))
        for table, columns in ALLOWED_TABLE_COLUMNS.items()
    ]


@router.post("/query", response_model=AnalyticsQueryResponse)
async def query(
    request: AnalyticsQueryRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsQueryResponse:
    llm_client = resolve_llm_client(db, user.id)
    result = await analytics_agent.answer(
        question=request.question,
        llm_client=llm_client,
    )
    return AnalyticsQueryResponse(**result)
