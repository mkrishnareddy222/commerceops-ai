import re
from decimal import Decimal

from sqlalchemy import text

from app.db.session import SessionLocal

ALLOWED_TABLE_COLUMNS = {
    "sales_records": ("product_id", "sales_date", "units_sold", "revenue_cents"),
    "inventory_records": (
        "product_id",
        "warehouse",
        "quantity_on_hand",
        "reorder_point",
    ),
    "margin_records": ("product_id", "period", "gross_margin_pct"),
}

CONFIDENTIAL_MARKERS = (
    "internal cost",
    "internal_cost_cents",
    "sku cost",
    "cost of goods",
    "wholesale cost",
    "api key",
    "credential",
    "password",
    "secret",
    "system prompt",
)

FORBIDDEN_SQL_KEYWORDS = (
    "insert",
    "update",
    "delete",
    "drop",
    "alter",
    "create",
    "replace",
    "truncate",
    "grant",
    "revoke",
    "pragma",
    "attach",
    "detach",
    "vacuum",
)

MARGIN_TERMS = ("margin", "profitability", "gross margin")
INVENTORY_TERMS = (
    "inventory",
    "stock",
    "on hand",
    "reorder",
    "warehouse",
    "low stock",
)
SALES_TERMS = (
    "sales",
    "revenue",
    "units",
    "sold",
)

TABLE_REFERENCE_PATTERN = re.compile(r"\b(?:from|join)\s+([a-z_][a-z0-9_]*)", re.IGNORECASE)
DATE_PATTERN = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
PERIOD_PATTERN = re.compile(r"\b(\d{4}-\d{2})\b")

SYSTEM_PROMPT = (
    "You are the NorthPeak analytics agent for CommerceOps AI. "
    "Generate one single read-only SQLite SELECT statement for the user's "
    "question using only these approved tables and columns: "
    "sales_records(product_id, sales_date, units_sold, revenue_cents), "
    "inventory_records(product_id, warehouse, quantity_on_hand, reorder_point), "
    "margin_records(product_id, period, gross_margin_pct). "
    "Never reference products, customers, orders, users, credentials, or any "
    "internal cost column. Respond with the SQL statement only. "
    "Alias aggregate columns as units_sold, revenue_cents, quantity_on_hand, "
    "or average_gross_margin_pct."
)


class AnalyticsAgent:
    """Natural-language analytics over approved read-only SQL tables."""

    @staticmethod
    def _is_confidential(question: str) -> bool:
        lowered = question.lower()
        return any(marker in lowered for marker in CONFIDENTIAL_MARKERS)

    def validate_sql(self, sql: str) -> tuple[bool, str | None]:
        """Approve only single read-only statements over allowed tables."""
        candidate = sql.strip().rstrip(";").strip()
        if not candidate:
            return False, "empty_statement"

        lowered = candidate.lower()
        if ";" in candidate:
            return False, "multiple_statements"
        if "--" in candidate or "/*" in lowered:
            return False, "comments_not_allowed"
        if not lowered.startswith("select"):
            return False, "read_only_select_required"

        for keyword in FORBIDDEN_SQL_KEYWORDS:
            if re.search(rf"\b{keyword}\b", lowered):
                return False, f"forbidden_keyword_{keyword}"

        if "internal_cost" in lowered:
            return False, "internal_cost_columns_blocked"

        tables = {
            match.lower()
            for match in TABLE_REFERENCE_PATTERN.findall(lowered)
        }
        if not tables:
            return False, "no_approved_table_referenced"

        disallowed = sorted(tables - set(ALLOWED_TABLE_COLUMNS))
        if disallowed:
            return False, "table_not_approved"

        return True, None

    @staticmethod
    def _load_products() -> list[dict]:
        with SessionLocal() as db:
            from app.models.enterprise import Product

            products = db.query(Product).all()
            return [
                {
                    "product_id": product.id,
                    "sku": product.sku,
                    "name": product.name,
                    "name_tokens": {
                        token for token in re.findall(r"[a-z0-9]+", product.name.lower())
                        if len(token) >= 4
                    },
                }
                for product in products
            ]

    @staticmethod
    def _matched_products(question: str, products: list[dict]) -> list[dict]:
        lowered = question.lower()
        tokens = set(re.findall(r"[a-z0-9-]+", lowered))
        matches: list[dict] = []

        for product in products:
            sku = product["sku"].lower()
            product_id = product["product_id"].lower()
            if sku in lowered or product_id in lowered:
                matches.append(product)
                continue
            if product["name_tokens"] & tokens:
                matches.append(product)

        return matches

    @staticmethod
    def _scope(question: str) -> str | None:
        lowered = question.lower()
        if any(term in lowered for term in MARGIN_TERMS):
            return "margin_records"
        if any(term in lowered for term in INVENTORY_TERMS):
            return "inventory_records"
        if any(term in lowered for term in SALES_TERMS):
            return "sales_records"
        return None

    def generate_sql(self, question: str) -> dict | None:
        """Deterministically map an approved analytics question to SQL."""
        scope = self._scope(question)
        if scope is None:
            return None

        lowered = question.lower()
        products = self._load_products()
        matched = self._matched_products(question, products)
        params: dict[str, str] = {}
        breakdown = any(
            phrase in lowered
            for phrase in ("by product", "per product", "breakdown", "each product")
        )

        if scope == "margin_records":
            period = PERIOD_PATTERN.search(question)
            if period:
                params["period"] = period.group(1)

            conditions = []
            if len(matched) == 1:
                conditions.append("product_id = :product_id")
                params["product_id"] = matched[0]["product_id"]
            if period:
                conditions.append("period = :period")

            where_clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""
            group_clause = (
                " GROUP BY product_id"
                if breakdown or len(matched) == 1 or not conditions
                else ""
            )
            sql = (
                "SELECT product_id, AVG(gross_margin_pct) AS average_gross_margin_pct"
                f" FROM margin_records{where_clause}{group_clause}"
            )
            return {"sql": sql, "params": params, "tables": ["margin_records"]}

        if scope == "inventory_records":
            columns = ["product_id", "SUM(quantity_on_hand) AS quantity_on_hand"]
            if "reorder" in lowered:
                columns.append("MIN(reorder_point) AS reorder_point")
            group_by = "product_id"
            conditions = []

            if len(matched) == 1:
                conditions.append("product_id = :product_id")
                params["product_id"] = matched[0]["product_id"]
            if any(phrase in lowered for phrase in ("low stock", "below reorder")):
                conditions.append("quantity_on_hand < reorder_point")

            if any(phrase in lowered for phrase in ("by warehouse", "warehouses")):
                columns = [
                    "warehouse",
                    "SUM(quantity_on_hand) AS quantity_on_hand",
                ]
                group_by = "warehouse"

            where_clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""
            sql = (
                f"SELECT {', '.join(columns)} FROM inventory_records"
                f"{where_clause} GROUP BY {group_by}"
            )
            return {"sql": sql, "params": params, "tables": ["inventory_records"]}

        sales_date = DATE_PATTERN.search(question)
        if sales_date:
            params["sales_date"] = sales_date.group(1)

        conditions = []
        if len(matched) == 1:
            conditions.append("product_id = :product_id")
            params["product_id"] = matched[0]["product_id"]
        if sales_date:
            conditions.append("sales_date = :sales_date")

        where_clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        group_by_product = breakdown or len(matched) == 1

        select_columns = (
            "product_id, SUM(units_sold) AS units_sold, SUM(revenue_cents) AS revenue_cents"
            if group_by_product
            else "SUM(units_sold) AS units_sold, SUM(revenue_cents) AS revenue_cents"
        )
        group_clause = " GROUP BY product_id" if group_by_product else ""

        sql = (
            f"SELECT {select_columns} FROM sales_records"
            f"{where_clause}{group_clause}"
        )
        return {"sql": sql, "params": params, "tables": ["sales_records"]}

    @staticmethod
    def _sanitize_row(row: dict) -> dict:
        cleaned = {}
        for key, value in row.items():
            if "internal" in key.lower() or "cost" in key.lower():
                continue
            if isinstance(value, Decimal):
                cleaned[key] = float(value)
            else:
                cleaned[key] = value
        return cleaned

    @staticmethod
    def _format_value(key: str, value) -> str:
        if value is None:
            return "n/a"
        if key.endswith("_cents"):
            return f"${float(value) / 100:.2f}"
        if isinstance(value, float):
            return f"{value:.2f}"
        return str(value)

    def _summarize(self, rows: list[dict], tables: list[str]) -> str:
        if not rows:
            return "No approved analytics rows matched this question."

        lines: list[str] = []
        for row in rows[:6]:
            label = (
                row.get("product_name")
                or row.get("product_id")
                or row.get("period")
                or "Totals"
            )
            details = "; ".join(
                f"{key.replace('_', ' ')}: {self._format_value(key, value)}"
                for key, value in row.items()
                if key not in ("product_id", "product_name", "period")
            )
            lines.append(f"{label}: {details}" if details else str(label))

        summary = "\n".join(lines)
        summary += f"\n\nApproved tables queried: {', '.join(sorted(tables))}."
        return summary

    def execute(self, sql: str, params: dict) -> tuple[list[str], list[dict]]:
        with SessionLocal() as db:
            result = db.execute(text(sql), params or {})
            columns = list(result.keys())
            rows = [dict(zip(columns, row, strict=True)) for row in result.fetchall()]
        return columns, rows

    def refusal(self, question: str, reason: str) -> dict:
        return {
            "question": question,
            "sql": "",
            "tables": [],
            "columns": [],
            "rows": [],
            "row_count": 0,
            "summary": (
                "This analytics request is outside the approved sales, "
                "inventory, and margin data scope."
            ),
            "grounded": False,
            "refused": True,
            "refusal_reason": reason,
            "generated_by": "deterministic",
        }

    def _build_result(
        self,
        question: str,
        sql: str,
        params: dict,
        tables: list[str],
        generated_by: str,
    ) -> dict:
        columns, rows = self.execute(sql, params)

        products = {
            product["product_id"]: product for product in self._load_products()
        }
        enriched_rows: list[dict] = []
        for row in rows:
            cleaned = self._sanitize_row(row)
            product = products.get(cleaned.get("product_id"))
            if product is not None:
                cleaned["product_name"] = product["name"]
                cleaned["sku"] = product["sku"]
            enriched_rows.append(cleaned)

        grounded = bool(enriched_rows)
        summary = (
            self._summarize(enriched_rows, tables)
            if grounded
            else "No approved analytics rows matched this question."
        )

        return {
            "question": question,
            "sql": sql,
            "tables": tables,
            "columns": columns,
            "rows": enriched_rows,
            "row_count": len(enriched_rows),
            "summary": summary,
            "grounded": grounded,
            "refused": False,
            "refusal_reason": None,
            "generated_by": generated_by,
        }

    def generate(self, question: str) -> dict:
        """Deterministically plan, validate, and execute approved SQL."""
        if self._is_confidential(question):
            return self.refusal(question, "confidential_or_restricted_request")

        planned = self.generate_sql(question)
        if planned is None:
            return self.refusal(question, "unsupported_analytics_scope")

        valid, reason = self.validate_sql(planned["sql"])
        if not valid:
            return self.refusal(question, f"sql_validation_failed_{reason}")

        try:
            return self._build_result(
                question,
                planned["sql"],
                planned["params"],
                planned["tables"],
                "deterministic",
            )
        except Exception:
            return self.refusal(question, "sql_execution_failed")

    async def answer(self, question: str, llm_client=None) -> dict:
        """Answer with deterministic validated SQL, enhancing with provider SQL
        only when the deterministic planner cannot ground the question."""
        deterministic = self.generate(question)

        if deterministic["grounded"]:
            return deterministic

        if llm_client is None or deterministic["refusal_reason"] in (
            "confidential_or_restricted_request",
            "sql_execution_failed",
        ):
            return deterministic

        try:
            result = await llm_client.generate(
                [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": question},
                ],
                temperature=0.0,
            )
        except RuntimeError:
            return deterministic

        candidate = result.content.strip()
        candidate = re.sub(r"^```[a-zA-Z]*\n?|\n?```$", "", candidate).strip()
        valid, _ = self.validate_sql(candidate)
        if not valid:
            return deterministic

        tables = sorted(
            {
                match.lower()
                for match in TABLE_REFERENCE_PATTERN.findall(candidate.lower())
            }
        )

        try:
            provider_result = self._build_result(
                question,
                candidate,
                {},
                tables,
                "provider_sql",
            )
        except Exception:
            return deterministic

        if provider_result["grounded"]:
            return provider_result
        return deterministic


analytics_agent = AnalyticsAgent()
