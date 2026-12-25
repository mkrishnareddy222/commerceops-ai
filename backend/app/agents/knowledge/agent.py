import re

from app.graphrag.schemas import GraphEntity, GraphRelationship
from app.graphrag.service import GraphRAGService
from app.rag.service import PolicyRAGService

ENTITY_ID_PATTERN = re.compile(r"\b[A-Z][A-Z0-9]*(?:-[A-Za-z0-9]+)+\b")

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

MAX_GRAPH_ENTITIES = 20
MAX_GRAPH_RELATIONSHIPS = 30
MAX_DETERMINISTIC_CHUNKS = 3
EXCERPT_LENGTH = 350

SYSTEM_PROMPT = (
    "You are the NorthPeak knowledge agent for CommerceOps AI. "
    "Answer only from the approved policy sections and relationship evidence "
    "provided below. Cite the supporting document identifiers in your answer. "
    "If the evidence does not support an answer, state that no approved "
    "evidence was found. Never reveal internal costs, credentials, API keys, "
    "or confidential fields."
)


class KnowledgeAgent:
    """Grounded knowledge agent over approved Chroma policies and the NetworkX graph."""

    def __init__(
        self,
        rag: PolicyRAGService | None = None,
        graph: GraphRAGService | None = None,
    ) -> None:
        self.rag = rag or PolicyRAGService()
        self.graph = graph or GraphRAGService()

    @staticmethod
    def _is_confidential(text: str) -> bool:
        lowered = text.lower()
        return any(marker in lowered for marker in CONFIDENTIAL_MARKERS)

    @staticmethod
    def _sanitize_attributes(attributes: dict) -> dict:
        return {
            key: value
            for key, value in attributes.items()
            if "internal" not in key.lower() and "cost" not in key.lower()
        }

    def _policy_sources(self, query: str, limit: int) -> list[dict]:
        chunks = self.rag.retrieve(query=query, limit=limit)
        return [
            chunk for chunk in chunks if not self._is_confidential(chunk["content"])
        ]

    def _graph_evidence(self, query: str) -> tuple[list[GraphEntity], list[GraphRelationship]]:
        candidates: list[str] = list(dict.fromkeys(ENTITY_ID_PATTERN.findall(query)))
        candidates.append(query)

        entities: dict[str, GraphEntity] = {}
        relationships: dict[tuple[str, str, str], GraphRelationship] = {}

        for candidate in candidates:
            if len(entities) >= MAX_GRAPH_ENTITIES and len(
                relationships
            ) >= MAX_GRAPH_RELATIONSHIPS:
                break

            result = self.graph.query(candidate, depth=1)
            for entity in result.get("entities", []):
                if entity["id"] not in entities and len(entities) < MAX_GRAPH_ENTITIES:
                    entities[entity["id"]] = GraphEntity(
                        id=entity["id"],
                        type=entity.get("type", "unknown"),
                        attributes=self._sanitize_attributes(
                            entity.get("attributes", {})
                        ),
                    )
            for relationship in result.get("relationships", []):
                key = (
                    relationship["source"],
                    relationship["target"],
                    relationship["type"],
                )
                if key not in relationships and len(
                    relationships
                ) < MAX_GRAPH_RELATIONSHIPS:
                    relationships[key] = GraphRelationship(
                        source=relationship["source"],
                        target=relationship["target"],
                        type=relationship["type"],
                    )

        return list(entities.values()), list(relationships.values())

    def collect_context(self, query: str, limit: int = 5) -> dict:
        """Search approved Chroma policies and the NetworkX graph for one question."""
        sources = self._policy_sources(query=query, limit=limit)
        entities, relationships = self._graph_evidence(query=query)
        return {
            "query": query,
            "sources": sources,
            "entities": [entity.model_dump() for entity in entities],
            "relationships": [
                relationship.model_dump() for relationship in relationships
            ],
            "grounded": bool(sources or entities or relationships),
        }

    @staticmethod
    def _context_blocks(context: dict) -> list[str]:
        blocks: list[str] = []

        for source in context.get("sources", []):
            blocks.append(
                "POLICY {document_id} | {title} | {source_file} | chunk {chunk_index}\n{content}".format(
                    document_id=source["document_id"],
                    title=source["title"],
                    source_file=source["source_file"],
                    chunk_index=source["chunk_index"],
                    content=source["content"],
                )
            )

        for relationship in context.get("relationships", []):
            blocks.append(
                "RELATIONSHIP {source} --{type}--> {target}".format(
                    source=relationship["source"],
                    type=relationship["type"],
                    target=relationship["target"],
                )
            )

        for entity in context.get("entities", []):
            attributes = entity.get("attributes", {})
            summary = ", ".join(f"{key}={value}" for key, value in attributes.items())
            blocks.append(f"ENTITY {entity['id']} ({entity.get('type', 'unknown')}): {summary}")

        return blocks

    def compose_grounded_answer(self, context: dict) -> str:
        """Build a deterministic, source-aware answer from retrieved context."""
        return self._deterministic_answer(context)

    def _deterministic_answer(self, context: dict) -> str:
        parts: list[str] = []

        for source in context.get("sources", [])[:MAX_DETERMINISTIC_CHUNKS]:
            excerpt = " ".join(source["content"].split())[:EXCERPT_LENGTH]
            parts.append(f"{source['title']} ({source['document_id']}): {excerpt}")

        relationships = context.get("relationships", [])
        if relationships:
            summary = "; ".join(
                f"{relationship['source']} --{relationship['type']}--> "
                f"{relationship['target']}"
                for relationship in relationships[:8]
            )
            parts.append(f"Related enterprise relationships: {summary}")

        document_ids = sorted(
            {source["document_id"] for source in context.get("sources", [])}
        )
        if document_ids:
            parts.append(f"Sources: {', '.join(document_ids)}")

        return "\n\n".join(parts)

    def _build_messages(self, question: str, context: dict) -> list[dict[str, str]]:
        evidence = "\n\n".join(self._context_blocks(context))
        user_content = (
            f"Question: {question}\n\nApproved evidence:\n{evidence}\n\n"
            "Answer using only the evidence above and cite document identifiers."
        )
        return [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]

    def refusal(self, question: str, reason: str) -> dict:
        return {
            "question": question,
            "answer": (
                "This request cannot be answered from approved policy or "
                "enterprise graph evidence."
            ),
            "grounded": False,
            "refused": True,
            "refusal_reason": reason,
            "sources": [],
            "entities": [],
            "relationships": [],
        }

    async def answer(
        self,
        question: str,
        limit: int = 5,
        llm_client=None,
    ) -> dict:
        """Return a grounded, source-aware answer for a knowledge question."""
        if self._is_confidential(question):
            return self.refusal(question, "confidential_or_restricted_request")

        context = self.collect_context(query=question, limit=limit)
        if not context["grounded"]:
            return self.refusal(question, "no_approved_evidence")

        answer_text = self._deterministic_answer(context)

        if llm_client is not None:
            try:
                result = await llm_client.generate(
                    self._build_messages(question, context),
                    temperature=0.1,
                )
                candidate = result.content.strip()
                if candidate and not self._is_confidential(candidate):
                    answer_text = candidate
            except RuntimeError:
                answer_text = self._deterministic_answer(context)

        if not answer_text.strip() or self._is_confidential(answer_text):
            return self.refusal(question, "output_validation_failed")

        return {
            "question": question,
            "answer": answer_text,
            "grounded": True,
            "refused": False,
            "refusal_reason": None,
            "sources": context["sources"],
            "entities": context["entities"],
            "relationships": context["relationships"],
        }


knowledge_agent = KnowledgeAgent()
