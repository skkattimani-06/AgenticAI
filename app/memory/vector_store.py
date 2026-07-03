"""
Vector store — ChromaDB wrapper for long-term semantic memory.

Stores embeddings of past emails/interactions so the Memory Agent can
retrieve relevant context (e.g. "how have I replied to this sender before?").
"""

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import settings


class VectorStore:
    def __init__(self) -> None:
        self._client = chromadb.PersistentClient(
            path=settings.CHROMA_PERSIST_DIR,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(name="email_memory")

    def add_email_memory(self, doc_id: str, text: str, metadata: dict) -> None:
        self._collection.upsert(ids=[doc_id], documents=[text], metadatas=[metadata])

    def query_similar(self, text: str, n_results: int = 5, where: dict | None = None) -> list[dict]:
        results = self._collection.query(query_texts=[text], n_results=n_results, where=where)
        docs = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]
        return [
            {"document": doc, "metadata": meta, "distance": dist}
            for doc, meta, dist in zip(docs, metadatas, distances)
        ]


vector_store = VectorStore()
