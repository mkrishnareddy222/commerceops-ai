from uuid import uuid4

from fastapi.testclient import TestClient

from app.agents.knowledge.agent import KnowledgeAgent
from app.main import app

client = TestClient(app)


def create_employee_headers() -> dict[str, str]:
    email = f"knowledge-{uuid4()}@example.com"
    password = "StrongPassword!123"

    signup = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password, "display_name": "Knowledge User"},
    )
    assert signup.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def rebuild_retrieval_assets() -> None:
    rag_rebuild = client.post("/api/v1/rag/rebuild")
    assert rag_rebuild.status_code == 200

    graph_rebuild = client.post("/api/v1/graphrag/rebuild")
    assert graph_rebuild.status_code == 200


class StubRAG:
    def retrieve(self, query: str, limit: int = 5, document_type=None) -> list[dict]:
        del query, limit, document_type
        return [
            {
                "document_id": "return-policy",
                "title": "NorthPeak Return Policy",
                "document_type": "return",
                "source_file": "return-policy.md",
                "chunk_index": 0,
                "content": "Standard return window is 30 days from delivery.",
                "distance": 0.05,
            }
        ]


class StubEmptyRAG:
    def retrieve(self, query: str, limit: int = 5, document_type=None) -> list[dict]:
        del query, limit, document_type
        return []


class StubEmptyGraph:
    def query(self, entity: str, depth: int = 1) -> dict:
        del entity, depth
        return {"entity": "", "entities": [], "relationships": []}


class StubGraph:
    def query(self, entity: str, depth: int = 1) -> dict:
        if entity == "ORD-1003":
            return {
                "entity": entity,
                "entities": [
                    {
                        "id": "order:ORD-1003",
                        "type": "order",
                        "attributes": {"status": "delivered"},
                    }
                ],
                "relationships": [
                    {
                        "source": "customer:CUST-1003",
                        "target": "order:ORD-1003",
                        "type": "placed",
                    }
                ],
            }
        return {"entity": entity, "entities": [], "relationships": []}


def test_knowledge_endpoints_require_authentication() -> None:
    answer = client.post("/api/v1/knowledge/answer", json={"question": "Return policy?"})
    search = client.post("/api/v1/knowledge/search", json={"query": "Return policy?"})

    assert answer.status_code == 401
    assert search.status_code == 401


def test_knowledge_agent_combines_rag_and_graph_context() -> None:
    agent = KnowledgeAgent(rag=StubRAG(), graph=StubGraph())  # type: ignore[arg-type]

    context = agent.collect_context("What is the return window for order ORD-1003?")

    assert context["grounded"] is True
    assert context["sources"][0]["document_id"] == "return-policy"
    assert any(entity["id"] == "order:ORD-1003" for entity in context["entities"])
    assert any(
        relationship["type"] == "placed"
        for relationship in context["relationships"]
    )


def test_knowledge_agent_refuses_unsupported_questions() -> None:
    import asyncio

    agent = KnowledgeAgent(  # type: ignore[arg-type]
        rag=StubEmptyRAG(),
        graph=StubEmptyGraph(),
    )

    result = asyncio.run(
        agent.answer(question="Unrelated question with no evidence", llm_client=None)
    )

    assert result["refused"] is True
    assert result["refusal_reason"] == "no_approved_evidence"
    assert result["grounded"] is False
    assert result["sources"] == []
    assert result["entities"] == []


def test_knowledge_agent_rejects_confidential_requests() -> None:
    import asyncio

    agent = KnowledgeAgent(rag=StubRAG(), graph=StubGraph())  # type: ignore[arg-type]

    result = asyncio.run(
        agent.answer(
            question="What is the internal sku cost for NP-APP-1001?",
            llm_client=None,
        )
    )

    assert result["refused"] is True
    assert result["refusal_reason"] == "confidential_or_restricted_request"
    assert result["sources"] == []


def test_knowledge_answer_endpoint_returns_grounded_sources() -> None:
    headers = create_employee_headers()
    rebuild_retrieval_assets()

    response = client.post(
        "/api/v1/knowledge/answer",
        headers=headers,
        json={"question": "What is the standard return window?", "limit": 3},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["grounded"] is True
    assert body["refused"] is False
    assert body["answer"]
    assert body["sources"]
    assert body["sources"][0]["document_id"].endswith("policy")
    assert body["sources"][0]["source_file"].endswith(".md")


def test_knowledge_search_endpoint_returns_graph_evidence() -> None:
    headers = create_employee_headers()
    rebuild_retrieval_assets()

    response = client.post(
        "/api/v1/knowledge/search",
        headers=headers,
        json={"query": "Which policy governs return RET-1001 on order ORD-1003?", "limit": 3},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["grounded"] is True
    assert any(entity["id"].startswith("order:") for entity in body["entities"])


def test_supervisor_knowledge_route_is_grounded_and_source_aware() -> None:
    headers = create_employee_headers()
    rebuild_retrieval_assets()

    response = client.post(
        "/api/v1/supervisor/run",
        headers=headers,
        json={
            "conversation_id": "knowledge-route-test",
            "text": "What is the return policy for order ORD-1003?",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["route"] == "knowledge"
    assert body["grounded"] is True
    assert body["sources"]
    assert any(item["kind"] == "policy_source" for item in body["retrieved_context"])
    assert any(
        call["tool"] == "rag_retrieval" and call["status"] == "completed"
        for call in body["tool_calls"]
    )


def test_chat_knowledge_route_returns_sources_without_provider_credential() -> None:
    headers = create_employee_headers()
    rebuild_retrieval_assets()

    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "conversation_id": "knowledge-chat-test",
            "message": "What is the return policy?",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["route"] == "knowledge"
    assert body["grounded"] is True
    assert body["refused"] is False
    assert body["sources"]
    assert body["sources"][0]["document_id"]
