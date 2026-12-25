from pathlib import Path

import networkx as nx
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.enterprise import (
    Customer,
    Order,
    OrderItem,
    Policy,
    Product,
    ReturnRequest,
    SupportTicket,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
GRAPH_DIR = PROJECT_ROOT / "data" / "retriever"
GRAPH_PATH = GRAPH_DIR / "commerceops.graphml"


class GraphRAGService:
    def __init__(self) -> None:
        self.graph = nx.DiGraph()
        GRAPH_DIR.mkdir(parents=True, exist_ok=True)

    def rebuild(self) -> dict:
        graph = nx.DiGraph()

        with SessionLocal() as db:
            self._add_customers(graph, db)
            self._add_products(graph, db)
            self._add_orders(graph, db)
            self._add_order_items(graph, db)
            self._add_returns(graph, db)
            self._add_tickets(graph, db)
            self._add_policies(graph, db)

        self.graph = graph
        nx.write_graphml(graph, GRAPH_PATH)
        return {
            "node_count": graph.number_of_nodes(),
            "edge_count": graph.number_of_edges(),
            "graph_path": str(GRAPH_PATH),
        }

    @staticmethod
    def _add_customers(graph: nx.DiGraph, db: Session) -> None:
        for customer in db.query(Customer).all():
            graph.add_node(
                f"customer:{customer.id}",
                type="customer",
                name=customer.name,
                segment=customer.segment,
            )

    @staticmethod
    def _add_products(graph: nx.DiGraph, db: Session) -> None:
        for product in db.query(Product).all():
            graph.add_node(
                f"product:{product.id}",
                type="product",
                name=product.name,
                sku=product.sku,
                category=product.category,
            )

    @staticmethod
    def _add_orders(graph: nx.DiGraph, db: Session) -> None:
        for order in db.query(Order).all():
            node = f"order:{order.id}"
            graph.add_node(
                node,
                type="order",
                status=order.status,
                approval_status=order.approval_status,
                total_cents=order.total_cents,
            )
            graph.add_edge(
                f"customer:{order.customer_id}",
                node,
                type="placed",
            )

    @staticmethod
    def _add_order_items(graph: nx.DiGraph, db: Session) -> None:
        for item in db.query(OrderItem).all():
            graph.add_edge(
                f"order:{item.order_id}",
                f"product:{item.product_id}",
                type="contains",
                quantity=item.quantity,
                unit_price_cents=item.unit_price_cents,
            )

    @staticmethod
    def _add_returns(graph: nx.DiGraph, db: Session) -> None:
        for return_request in db.query(ReturnRequest).all():
            node = f"return:{return_request.id}"
            graph.add_node(
                node,
                type="return",
                status=return_request.status,
                reason=return_request.reason,
                refund_cents=return_request.refund_cents,
            )
            graph.add_edge(
                f"order:{return_request.order_id}",
                node,
                type="has_return",
            )

    @staticmethod
    def _add_tickets(graph: nx.DiGraph, db: Session) -> None:
        for ticket in db.query(SupportTicket).all():
            node = f"ticket:{ticket.id}"
            graph.add_node(
                node,
                type="ticket",
                subject=ticket.subject,
                status=ticket.status,
            )
            graph.add_edge(
                f"customer:{ticket.customer_id}",
                node,
                type="owns",
            )
            if ticket.order_id:
                graph.add_edge(
                    f"order:{ticket.order_id}",
                    node,
                    type="related_to",
                )

    @staticmethod
    def _add_policies(graph: nx.DiGraph, db: Session) -> None:
        for policy in db.query(Policy).all():
            graph.add_node(
                f"policy:{policy.id}",
                type="policy",
                title=policy.title,
                document_type=policy.document_type,
                active=str(policy.active),
            )

            if policy.document_type == "return":
                for node in [node for node in graph.nodes if node.startswith("return:")]:
                    graph.add_edge(node, f"policy:{policy.id}", type="governed_by")
            elif policy.document_type == "refund":
                for node in [node for node in graph.nodes if node.startswith("return:")]:
                    graph.add_edge(node, f"policy:{policy.id}", type="governed_by")
            elif policy.document_type == "support":
                for node in [node for node in graph.nodes if node.startswith("ticket:")]:
                    graph.add_edge(node, f"policy:{policy.id}", type="governed_by")

    def status(self) -> dict:
        if not self.graph.number_of_nodes() and GRAPH_PATH.exists():
            self.graph = nx.read_graphml(GRAPH_PATH)
        return {
            "node_count": self.graph.number_of_nodes(),
            "edge_count": self.graph.number_of_edges(),
            "graph_path": str(GRAPH_PATH),
            "persisted": GRAPH_PATH.exists(),
        }

    def resolve_node(self, entity: str) -> str | None:
        normalized = entity.strip().lower()
        if normalized in {"", "[object object]"}:
            return None

        exact_matches = [node for node in self.graph.nodes if normalized in node.lower()]
        if exact_matches:
            return exact_matches[0]

        for node, attributes in self.graph.nodes(data=True):
            searchable = " ".join(str(value).lower() for value in attributes.values())
            if normalized in searchable:
                return node
        return None

    def query(self, entity: str, depth: int = 2) -> dict:
        if not self.graph.number_of_nodes():
            self.status()

        node = self.resolve_node(entity)
        if node is None:
            return {"entity": entity, "entities": [], "relationships": []}

        subgraph = nx.ego_graph(
            self.graph,
            node,
            radius=depth,
            undirected=True,
            distance=None,
        )

        entities = []
        for node_id, attributes in subgraph.nodes(data=True):
            entities.append(
                {
                    "id": node_id,
                    "type": attributes.get("type", "unknown"),
                    "attributes": dict(attributes),
                }
            )

        relationships = []
        for source, target, attributes in subgraph.edges(data=True):
            relationships.append(
                {
                    "source": source,
                    "target": target,
                    "type": attributes.get("type", "related_to"),
                }
            )

        return {
            "entity": entity,
            "entities": entities,
            "relationships": relationships,
        }
