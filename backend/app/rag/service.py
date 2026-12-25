import hashlib
from pathlib import Path

import chromadb

from app.rag.embeddings import DeterministicEmbeddingFunction

PROJECT_ROOT = Path(__file__).resolve().parents[3]
POLICY_DIR = PROJECT_ROOT / "data" / "policies"
CHROMA_DIR = PROJECT_ROOT / "data" / "retriever" / "chroma"


class PolicyRAGService:
    def __init__(self) -> None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self._embedding = DeterministicEmbeddingFunction()
        self._collection = self._client.get_or_create_collection(
            name="approved_policies",
            embedding_function=self._embedding,
            metadata={"hnsw:space": "cosine"},
        )

    def _collection_handle(self):
        try:
            self._collection.count()
            return self._collection
        except Exception:
            self._collection = self._client.get_or_create_collection(
                name="approved_policies",
                embedding_function=self._embedding,
                metadata={"hnsw:space": "cosine"},
            )
            return self._collection

    @staticmethod
    def chunk_text(text: str, chunk_size: int = 700, overlap: int = 100) -> list[str]:
        paragraphs = [part.strip() for part in text.split("\n") if part.strip()]
        chunks: list[str] = []
        current = ""

        for paragraph in paragraphs:
            candidate = f"{current}\n{paragraph}".strip()
            if len(candidate) <= chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = paragraph

                while len(current) > chunk_size:
                    chunks.append(current[:chunk_size])
                    current = current[-overlap:] if overlap else ""

        if current:
            chunks.append(current)
        return chunks

    def rebuild(self) -> dict:
        self._client.delete_collection("approved_policies")
        self._collection = self._client.get_or_create_collection(
            name="approved_policies",
            embedding_function=self._embedding,
            metadata={"hnsw:space": "cosine"},
        )

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, str]] = []

        for path in sorted(POLICY_DIR.glob("*.md")):
            content = path.read_text(encoding="utf-8").strip()
            title = content.splitlines()[0].lstrip("# ").strip() if content else path.stem
            document_type = path.stem.replace("-policy", "")

            for index, chunk in enumerate(self.chunk_text(content)):
                digest = hashlib.sha256(f"{path.name}:{index}:{chunk}".encode()).hexdigest()[:16]
                ids.append(digest)
                documents.append(chunk)
                metadatas.append(
                    {
                        "document_id": path.stem,
                        "title": title,
                        "document_type": document_type,
                        "source_file": path.name,
                        "approved": "true",
                        "chunk_index": str(index),
                    }
                )

        if documents:
            self._collection.add(
                ids=ids,
                documents=documents,
                metadatas=metadatas,
            )

        return {
            "collection": "approved_policies",
            "document_count": len(list(POLICY_DIR.glob("*.md"))),
            "chunk_count": len(documents),
        }

    def status(self) -> dict:
        collection = self._collection_handle()
        return {
            "collection": "approved_policies",
            "chunk_count": collection.count(),
            "document_count": len(list(POLICY_DIR.glob("*.md"))),
            "persist_directory": str(CHROMA_DIR),
        }

    def retrieve(self, query: str, limit: int = 5, document_type: str | None = None) -> list[dict]:
        if not query.strip():
            return []

        result_limit = max(1, min(limit, 20))
        where = {"approved": "true"}
        if document_type:
            where["document_type"] = document_type

        collection = self._collection_handle()
        results = collection.query(
            query_texts=[query],
            n_results=min(result_limit, max(1, collection.count())),
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        retrieved: list[dict] = []
        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        for document, metadata, distance in zip(documents, metadatas, distances, strict=False):
            retrieved.append(
                {
                    "document_id": metadata.get("document_id", ""),
                    "title": metadata.get("title", ""),
                    "document_type": metadata.get("document_type", ""),
                    "source_file": metadata.get("source_file", ""),
                    "chunk_index": int(metadata.get("chunk_index", "0")),
                    "content": document,
                    "distance": round(float(distance), 6),
                }
            )
        return retrieved
