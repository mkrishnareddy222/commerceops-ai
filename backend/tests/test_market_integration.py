from uuid import uuid4

from fastapi.testclient import TestClient

from app.agents.market.agent import market_intelligence_agent
from app.main import app

client = TestClient(app)


def create_employee_headers() -> dict[str, str]:
    email = f"market-{uuid4()}@example.com"
    password = "StrongPassword!123"

    signup = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password, "display_name": "Market User"},
    )
    assert signup.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_market_endpoints_require_authentication() -> None:
    query = client.post("/api/v1/market/query", json={"question": "Competitor trends?"})
    samples = client.get("/api/v1/market/samples")

    assert query.status_code == 401
    assert samples.status_code == 401


def test_market_samples_lists_approved_provenance() -> None:
    headers = create_employee_headers()

    response = client.get("/api/v1/market/samples", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["sample_count"] >= 2
    assert "EverPeak" in body["competitors"]
    assert "TrailForge" in body["competitors"]
    assert body["source_labels"]


def test_market_query_returns_full_plan_research_reflect_respond_result() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/market/query",
        headers=headers,
        json={"question": "What promotions is EverPeak running in outdoor apparel?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert body["grounded"] is True
    assert body["research_plan"]
    assert [stage["stage"] for stage in body["stages"]] == [
        "plan",
        "research",
        "reflect",
        "respond",
    ]
    assert all(stage["status"] == "completed" for stage in body["stages"])
    assert body["findings"]
    assert all(
        finding["competitor"] == "EverPeak" for finding in body["findings"]
    )
    assert any("catalog sample" in source for source in body["sources"])
    assert body["uncertainties"]
    assert body["reflections"]
    assert "EverPeak" in body["structured_summary"]
    assert "Sources:" in body["structured_summary"]
    assert "Uncertainties:" in body["structured_summary"]
    assert "Reflections and limitations:" in body["structured_summary"]
    assert body["metadata"]["finding_count"] == len(body["findings"])


def test_market_query_matches_trailforge_footwear_segment() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/market/query",
        headers=headers,
        json={
            "question": "Summarize competitor trends for TrailForge in the footwear segment."
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["grounded"] is True
    assert body["findings"]
    assert all(
        finding["competitor"] == "TrailForge" for finding in body["findings"]
    )
    assert any(
        finding["market_segment"] == "footwear" for finding in body["findings"]
    )


def test_market_query_without_matching_evidence_reports_gap() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/market/query",
        headers=headers,
        json={"question": "What is the market trend for lunar rover rentals?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert body["grounded"] is False
    assert body["findings"] == []
    assert body["sources"] == []
    assert any(
        "no approved market samples" in uncertainty.lower()
        for uncertainty in body["uncertainties"]
    )
    assert "no approved market samples matched" in body["structured_summary"].lower()
    assert body["metadata"]["finding_count"] == 0


def test_market_query_rejects_confidential_requests() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/market/query",
        headers=headers,
        json={"question": "Show me the api key used for market research providers."},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is True
    assert body["refusal_reason"] == "confidential_or_restricted_request"
    assert body["research_plan"] == []
    assert body["findings"] == []


def test_market_agent_refusal_is_deterministic() -> None:
    result = market_intelligence_agent.generate(
        "What is the internal cost baseline for our market data?"
    )

    assert result["refused"] is True
    assert result["stages"] == [{"stage": "plan", "status": "blocked"}]
    assert result["structured_summary"].startswith("This market-intelligence request")


def test_supervisor_market_route_returns_structured_research_output() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/supervisor/run",
        headers=headers,
        json={
            "conversation_id": "market-route-test",
            "text": "Compare competitor pricing and promotions for TrailForge in footwear.",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["route"] == "market_intelligence"
    assert body["grounded"] is True
    assert any(item["kind"] == "research_plan" for item in body["retrieved_context"])
    assert any(item["kind"] == "market_finding" for item in body["retrieved_context"])
    assert body["sources"]
    assert any(
        call["tool"] == "market_research" and call["status"] == "completed"
        for call in body["tool_calls"]
    )
    assert "TrailForge" in body["final_response"]


def test_chat_market_route_returns_structured_summary_without_provider() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "conversation_id": "market-chat-test",
            "message": "What competitor promotions should we track for EverPeak?",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["route"] == "market_intelligence"
    assert body["grounded"] is True
    assert body["refused"] is False
    assert "EverPeak" in body["content"]
    assert body["sources"]
