from fastapi import APIRouter

from app.graphrag.schemas import GraphQueryRequest, GraphQueryResponse
from app.graphrag.service import GraphRAGService

router = APIRouter(prefix="/api/v1/graphrag", tags=["NetworkX GraphRAG"])
_graph = GraphRAGService()


@router.post("/rebuild")
def rebuild() -> dict:
    return _graph.rebuild()


@router.get("/status")
def status() -> dict:
    return _graph.status()


@router.post("/query", response_model=GraphQueryResponse)
def query(request: GraphQueryRequest) -> GraphQueryResponse:
    return GraphQueryResponse(**_graph.query(request.entity, request.depth))
