from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agents.knowledge.agent import knowledge_agent
from app.agents.knowledge.schemas import (
    KnowledgeAnswerRequest,
    KnowledgeAnswerResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)
from app.auth.dependencies import get_current_user
from app.chat.router import resolve_llm_client
from app.db.session import get_db
from app.models.auth import User

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge agent"])


@router.post("/search", response_model=KnowledgeSearchResponse)
def search(
    request: KnowledgeSearchRequest,
    user: User = Depends(get_current_user),
) -> KnowledgeSearchResponse:
    del user
    context = knowledge_agent.collect_context(query=request.query, limit=request.limit)
    return KnowledgeSearchResponse(
        query=request.query,
        grounded=context["grounded"],
        sources=context["sources"],
        entities=context["entities"],
        relationships=context["relationships"],
    )


@router.post("/answer", response_model=KnowledgeAnswerResponse)
async def answer(
    request: KnowledgeAnswerRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KnowledgeAnswerResponse:
    llm_client = resolve_llm_client(db, user.id)
    result = await knowledge_agent.answer(
        question=request.question,
        limit=request.limit,
        llm_client=llm_client,
    )
    return KnowledgeAnswerResponse(**result)
