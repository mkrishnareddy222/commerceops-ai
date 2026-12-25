from pydantic import BaseModel, Field


class RAGRetrieveRequest(BaseModel):
    query: str = Field(min_length=2, max_length=20_000)
    limit: int = Field(default=5, ge=1, le=20)
    document_type: str | None = Field(default=None, max_length=80)


class RAGChunk(BaseModel):
    document_id: str
    title: str
    document_type: str
    source_file: str
    chunk_index: int
    content: str
    distance: float


class RAGRetrieveResponse(BaseModel):
    query: str
    chunks: list[RAGChunk]
