from fastapi import APIRouter

from app.rag.schemas import RAGRetrieveRequest, RAGRetrieveResponse
from app.rag.service import PolicyRAGService

router = APIRouter(prefix="/api/v1/rag", tags=["policy RAG"])
_rag = PolicyRAGService()


@router.post("/retrieve", response_model=RAGRetrieveResponse)
def retrieve(request: RAGRetrieveRequest) -> RAGRetrieveResponse:
    chunks = _rag.retrieve(
        query=request.query,
        limit=request.limit,
        document_type=request.document_type,
    )
    return RAGRetrieveResponse(query=request.query, chunks=chunks)


@router.post("/rebuild")
def rebuild() -> dict:
    return _rag.rebuild()


@router.get("/status")
def status() -> dict:
    return _rag.status()
