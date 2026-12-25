from uuid import uuid4

from fastapi.testclient import TestClient

from app.agents.analytics.agent import analytics_agent
from app.main import app

client = TestClient(app)


def create_employee_headers() -> dict[str, str]:
    email = f"analytics-{uuid4()}@example.com"
    password = "StrongPassword!123"

    signup = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": password, "display_name": "Analytics User"},
    )
    assert signup.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_analytics_endpoints_require_authentication() -> None:
    tables = client.get("/api/v1/analytics/tables")
    query = client.post("/api/v1/analytics/query", json={"question": "Total sales?"})

    assert tables.status_code == 401
    assert query.status_code == 401


def test_analytics_lists_only_approved_tables_and_columns() -> None:
    headers = create_employee_headers()

    response = client.get("/api/v1/analytics/tables", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert {table["table"] for table in body} == {
        "sales_records",
        "inventory_records",
        "margin_records",
    }
    for table in body:
        assert "internal_cost_cents" not in table["columns"]


def test_analytics_sales_question_returns_structured_rows() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/analytics/query",
        headers=headers,
        json={
            "question": "What are the total units sold and revenue for the Alpine Shell Jacket?"
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert body["grounded"] is True
    assert "sales_records" in body["tables"]
    assert "FROM sales_records" in body["sql"]
    assert body["row_count"] >= 1
    row = body["rows"][0]
    assert row["units_sold"] == 42
    assert row["revenue_cents"] == 1045800
    assert row["product_name"] == "Alpine Shell Jacket"
    assert "internal" not in " ".join(row.keys()).lower()
    assert "$" in body["summary"]


def test_analytics_inventory_by_warehouse() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/analytics/query",
        headers=headers,
        json={"question": "How much inventory is on hand by warehouse?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["tables"] == ["inventory_records"]
    assert body["grounded"] is True
    assert any("warehouse" in row for row in body["rows"])
    assert body["summary"]


def test_analytics_margin_by_period() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/analytics/query",
        headers=headers,
        json={"question": "What is the average gross margin by product for period 2026-12?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["tables"] == ["margin_records"]
    assert body["grounded"] is True
    assert any("average_gross_margin_pct" in row for row in body["rows"])


def test_analytics_rejects_confidential_cost_questions() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/analytics/query",
        headers=headers,
        json={"question": "What is the internal sku cost for NP-APP-1001?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is True
    assert body["refusal_reason"] == "confidential_or_restricted_request"
    assert body["sql"] == ""
    assert body["rows"] == []


def test_analytics_sql_validator_blocks_unapproved_access() -> None:
    valid, _ = analytics_agent.validate_sql(
        "SELECT SUM(units_sold) FROM sales_records"
    )
    assert valid is True

    write_sql, write_reason = analytics_agent.validate_sql(
        "UPDATE sales_records SET units_sold = 0"
    )
    assert write_sql is False
    assert write_reason == "read_only_select_required"

    drop_sql, drop_reason = analytics_agent.validate_sql(
        "SELECT * FROM sales_records; DROP TABLE customers"
    )
    assert drop_sql is False
    assert drop_reason == "multiple_statements"

    foreign_sql, foreign_reason = analytics_agent.validate_sql(
        "SELECT email FROM customers"
    )
    assert foreign_sql is False
    assert foreign_reason == "table_not_approved"

    cost_sql, cost_reason = analytics_agent.validate_sql(
        "SELECT internal_cost_cents FROM products"
    )
    assert cost_sql is False
    assert cost_reason in {"table_not_approved", "internal_cost_columns_blocked"}


def test_analytics_sql_validator_blocks_internal_cost_columns() -> None:
    sql, reason = analytics_agent.validate_sql(
        "SELECT SUM(internal_cost_cents) FROM sales_records"
    )
    assert sql is False
    assert reason == "internal_cost_columns_blocked"


def test_analytics_out_of_scope_question_refuses() -> None:
    result = analytics_agent.generate(
        "How many support tickets are open for customer CUST-1001?"
    )

    assert result["refused"] is True
    assert result["refusal_reason"] == "unsupported_analytics_scope"
    assert result["rows"] == []
    assert result["sql"] == ""


def test_supervisor_analytics_route_returns_grounded_sql_result() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/supervisor/run",
        headers=headers,
        json={
            "conversation_id": "analytics-route-test",
            "text": "What is the total sales revenue by product?",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["route"] == "analytics"
    assert body["grounded"] is True
    assert any(item["kind"] == "sql_query" for item in body["retrieved_context"])
    assert any(item["kind"] == "sql_result" for item in body["retrieved_context"])
    assert any(
        call["tool"] == "analytics_query" and call["status"] == "completed"
        for call in body["tool_calls"]
    )
    assert "sales_records" in body["final_response"]


def test_chat_analytics_route_returns_structured_summary_without_provider() -> None:
    headers = create_employee_headers()

    response = client.post(
        "/api/v1/chat",
        headers=headers,
        json={
            "conversation_id": "analytics-chat-test",
            "message": "How much inventory do we have on hand by warehouse?",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["route"] == "analytics"
    assert body["grounded"] is True
    assert body["refused"] is False
    assert "warehouse" in body["content"].lower()
