from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.analytics.agent import analytics_agent
from app.agents.knowledge.agent import knowledge_agent
from app.agents.market.agent import market_intelligence_agent
from app.auth.dependencies import get_current_user
from app.chat.cache import HybridChatCache
from app.chat.schemas import ChatHistoryResponse, ChatRequest, ChatResponse
from app.core.config import get_settings
from app.credentials.service import get_llm_client
from app.db.session import get_db
from app.llm.groq_client import GroqClient
from app.models.auth import User
from app.supervisor.runtime import supervisor_runtime

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])
_chat_cache = HybridChatCache(get_settings().redis_url)


def _cache() -> HybridChatCache:
    return _chat_cache


def resolve_llm_client(db: Session, user_id: str):
    personal_client = get_llm_client(db, user_id)
    if personal_client is not None:
        return personal_client

    settings = get_settings()
    if settings.groq_api_key:
        return GroqClient()
    return None


@router.get("/{conversation_id}/history", response_model=ChatHistoryResponse)
async def get_history(
    conversation_id: str,
    user: User = Depends(get_current_user),
) -> ChatHistoryResponse:
    cache_key = f"{user.id}:{conversation_id}"
    messages = await _cache().get(cache_key)
    return ChatHistoryResponse(conversation_id=conversation_id, messages=messages)


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    cache_key = f"{user.id}:{request.conversation_id}"
    messages = await _cache().get(cache_key)

    if request.message.strip().lower() == "/compact":
        if not messages:
            return ChatResponse(
                conversation_id=request.conversation_id,
                content="There is no conversation history to compact.",
                compacted=True,
            )

        llm = resolve_llm_client(db, user.id)
        if llm is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="No provider credential configured. Choose a provider in Settings.",
            )

        compact_prompt = (
            "Summarize this conversation into a compact factual context. "
            "Preserve decisions, user preferences, names, unresolved questions, "
            "and important facts. Do not include filler."
        )
        compact_messages = [{"role": "system", "content": compact_prompt}, *messages]

        try:
            result = await llm.generate(compact_messages, temperature=0.1)
        except RuntimeError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

        compacted_history = [
            {"role": "system", "content": "Conversation summary:"},
            {"role": "assistant", "content": result.content.strip()},
        ]
        await _cache().set(cache_key, compacted_history)
        return ChatResponse(
            conversation_id=request.conversation_id,
            content="Conversation history compacted.",
            compacted=True,
        )

    history_messages = [*messages, {"role": "user", "content": request.message}]

    supervisor_result = await supervisor_runtime.invoke(
        {
            "conversation_id": request.conversation_id,
            "user_id": user.id,
            "employee_role": user.role,
            "raw_text": request.message,
        },
        thread_id=f"{user.id}:{request.conversation_id}",
    )

    route_result = {
        "intent": supervisor_result.get("intent", "unknown"),
        "route": supervisor_result.get("route", "unknown"),
        "confidence": supervisor_result.get("confidence", 0.0),
    }

    if supervisor_result.get("status") == "blocked":
        final_response = supervisor_result.get(
            "final_response",
            "Request blocked by input safety controls.",
        )
        await _cache().set(cache_key, [*history_messages, {"role": "assistant", "content": final_response}])
        return ChatResponse(
            conversation_id=request.conversation_id,
            content=final_response,
            intent="blocked",
            route="blocked",
            confidence=1.0,
        )

    if supervisor_result.get("approval_status") == "pending":
        final_response = supervisor_result.get(
            "final_response",
            "Approval required before this request can proceed.",
        )
        await _cache().set(cache_key, [*history_messages, {"role": "assistant", "content": final_response}])
        return ChatResponse(
            conversation_id=request.conversation_id,
            content=final_response,
            intent=route_result["intent"],
            route=route_result["route"],
            confidence=route_result["confidence"],
            approval_id=supervisor_result.get("approval_id"),
        )

    llm_client = resolve_llm_client(db, user.id)

    if route_result["route"] == "knowledge":
        knowledge_result = await knowledge_agent.answer(
            question=request.message,
            limit=5,
            llm_client=llm_client,
        )
        await _cache().set(
            cache_key,
            [
                *history_messages,
                {"role": "assistant", "content": knowledge_result["answer"]},
            ],
        )
        return ChatResponse(
            conversation_id=request.conversation_id,
            content=knowledge_result["answer"],
            intent=route_result["intent"],
            route=route_result["route"],
            confidence=route_result["confidence"],
            grounded=knowledge_result["grounded"],
            refused=knowledge_result["refused"],
            refusal_reason=knowledge_result["refusal_reason"],
            sources=[
                {
                    "document_id": source["document_id"],
                    "title": source["title"],
                    "source_file": source["source_file"],
                }
                for source in knowledge_result["sources"]
            ],
        )

    if route_result["route"] == "analytics":
        analytics_result = await analytics_agent.answer(
            question=request.message,
            llm_client=llm_client,
        )
        await _cache().set(
            cache_key,
            [
                *history_messages,
                {"role": "assistant", "content": analytics_result["summary"]},
            ],
        )
        return ChatResponse(
            conversation_id=request.conversation_id,
            content=analytics_result["summary"],
            intent=route_result["intent"],
            route=route_result["route"],
            confidence=route_result["confidence"],
            grounded=analytics_result["grounded"],
            refused=analytics_result["refused"],
            refusal_reason=analytics_result["refusal_reason"],
            sources=[],
        )

    if route_result["route"] == "market_intelligence":
        market_result = await market_intelligence_agent.answer(
            question=request.message,
            llm_client=llm_client,
        )
        await _cache().set(
            cache_key,
            [
                *history_messages,
                {"role": "assistant", "content": market_result["structured_summary"]},
            ],
        )
        return ChatResponse(
            conversation_id=request.conversation_id,
            content=market_result["structured_summary"],
            intent=route_result["intent"],
            route=route_result["route"],
            confidence=route_result["confidence"],
            grounded=market_result["grounded"],
            refused=market_result["refused"],
            refusal_reason=market_result["refusal_reason"],
            sources=[
                {"source_label": source}
                for source in market_result["sources"]
            ],
        )

    if llm_client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No available LLM client. Configure your provider settings.",
        )

    try:
        result = await llm_client.generate(history_messages)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    updated_history = [*history_messages, {"role": "assistant", "content": result.content}]
    await _cache().set(cache_key, updated_history)

    return ChatResponse(
        conversation_id=request.conversation_id,
        content=result.content,
        intent=route_result["intent"],
        route=route_result["route"],
        confidence=route_result["confidence"],
    )
