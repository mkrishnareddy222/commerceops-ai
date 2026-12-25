from pydantic import BaseModel, Field


class GraphQueryRequest(BaseModel):
    entity: str = Field(min_length=1, max_length=200)
    depth: int = Field(default=2, ge=1, le=4)


class GraphEntity(BaseModel):
    id: str
    type: str
    attributes: dict = Field(default_factory=dict)


class GraphRelationship(BaseModel):
    source: str
    target: str
    type: str


class GraphQueryResponse(BaseModel):
    entity: str
    entities: list[GraphEntity]
    relationships: list[GraphRelationship]
