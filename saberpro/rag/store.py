"""Base vectorial (ChromaDB) con embeddings generados por Ollama."""
from __future__ import annotations

from dataclasses import dataclass

from ..config import Settings
from .chunking import Chunk


@dataclass
class SearchResult:
    text: str
    metadata: dict
    score: float            # similitud coseno (1 = idéntico)

    @property
    def citation(self) -> str:
        m = self.metadata
        return f"{m.get('source', '?')}, p. {m.get('page', '?')}"


class OllamaEmbedder:
    def __init__(self, settings: Settings):
        import ollama

        self.client = ollama.Client(host=settings.ollama_host)
        self.model = settings.embed_model
        # num_gpu=0 -> el modelo de embeddings corre en CPU y no compite por VRAM con el LLM
        self.options = {"num_gpu": 0} if settings.embed_device == "cpu" else {}

    def embed(self, texts: list[str], batch_size: int = 16) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), batch_size):
            resp = self.client.embed(model=self.model, input=texts[i:i + batch_size], options=self.options)
            vectors.extend(resp["embeddings"])
        return vectors


class VectorStore:
    def __init__(self, settings: Settings, embedder: OllamaEmbedder | None = None):
        import chromadb

        self.settings = settings
        settings.db_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(settings.db_dir))
        self.collection = self.client.get_or_create_collection(
            name=settings.collection,
            metadata={"hnsw:space": "cosine", "embed_model": settings.embed_model},
        )
        stored_model = (self.collection.metadata or {}).get("embed_model")
        if stored_model and stored_model != settings.embed_model:
            raise RuntimeError(
                f"La base vectorial se creó con '{stored_model}' y ahora se usa '{settings.embed_model}'. "
                "Vuelve a indexar con:  python -m scripts.indexar_corpus --reset"
            )
        self.embedder = embedder or OllamaEmbedder(settings)

    # ------------------------------------------------------------ escritura
    def add(self, chunks: list[Chunk], batch_size: int = 64, progress=None) -> int:
        total = 0
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            self.collection.upsert(
                ids=[c.id for c in batch],
                documents=[c.text for c in batch],
                metadatas=[c.metadata for c in batch],
                embeddings=self.embedder.embed([c.text for c in batch]),
            )
            total += len(batch)
            if progress:
                progress(total, len(chunks))
        return total

    def delete_source(self, source: str) -> None:
        self.collection.delete(where={"source": source})

    def reset(self) -> None:
        self.client.delete_collection(self.settings.collection)
        self.__init__(self.settings, self.embedder)

    # ------------------------------------------------------------- lectura
    def count(self) -> int:
        return self.collection.count()

    def sources(self) -> dict[str, dict]:
        """Documentos indexados con su módulo, tipo y número de fragmentos."""
        data = self.collection.get(include=["metadatas"])
        out: dict[str, dict] = {}
        for m in data["metadatas"]:
            info = out.setdefault(m["source"], {"module": m.get("module"), "doc_type": m.get("doc_type"), "chunks": 0})
            info["chunks"] += 1
        return out

    def search(self, query: str, k: int | None = None, module: str | None = None,
               doc_types: list[str] | None = None) -> list[SearchResult]:
        conditions = []
        if module:
            conditions.append({"module": {"$in": [module, "general"]}})
        if doc_types:
            conditions.append({"doc_type": {"$in": doc_types}})
        where = None
        if len(conditions) == 1:
            where = conditions[0]
        elif conditions:
            where = {"$and": conditions}

        res = self.collection.query(
            query_embeddings=self.embedder.embed([query]),
            n_results=k or self.settings.top_k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        return [
            SearchResult(text=doc, metadata=meta, score=round(1 - dist, 4))
            for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0])
        ]
