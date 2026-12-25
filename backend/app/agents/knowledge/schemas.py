from pydantic import BaseModel, Field

from app.graphrag.schemas import GraphEntity, GraphRelationship


class KnowledgeSource(BaseModel):
    document_id: str
    title: str
    document_type: str
    source_file: str
    chunk_index: int
    content: str
    distance: float


class KnowledgeAnswerRequest(BaseModel):
    question: str = Field(min_length=2, max_length=20_000)
    limit: int = Field(default=5, ge=1, le=10)


class KnowledgeAnswerResponse(BaseModel):
    question: str
    answer: str
    grounded: bool = False
    refused: bool = False
    refusal_reason: str | None = None
    sources: list[KnowledgeSource] = Field(default_factory=list)
    entities: list[GraphEntity] = Field(default_factory=list)
    relationships: list[GraphRelationship] = Field(default_factory=list)


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=20_000)
    limit: int = Field(default=5, ge=1, le=10)


class KnowledgeSearchResponse(BaseModel):
    query: str
    grounded: bool = False
    sources: list[KnowledgeSource] = Field(default_factory=list)
    entities: list[GraphEntity] = Field(default_factory=list)
    relationships: list[GraphRelationship] = Field(default_factory=list)
