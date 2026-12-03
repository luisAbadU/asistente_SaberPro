"""Proceso de indexación: documento -> fragmentos -> embeddings -> base vectorial."""
from __future__ import annotations

from pathlib import Path

from ..config import Settings
from .chunking import Chunk, chunk_document
from .loaders import Document, iter_corpus_files, load_file, load_url
from .store import VectorStore


def prepare(doc: Document, settings: Settings) -> list[Chunk]:
    return chunk_document(doc, settings.chunk_size, settings.chunk_overlap)


def ingest_document(doc: Document, store: VectorStore, progress=None) -> int:
    store.delete_source(doc.source)          # reindexar sin duplicar
    chunks = prepare(doc, store.settings)
    return store.add(chunks, progress=progress) if chunks else 0


def ingest_file(path: Path, store: VectorStore, module: str | None = None, progress=None) -> int:
    doc = load_file(path)
    if module:
        doc.metadata["module"] = module
    return ingest_document(doc, store, progress)


def ingest_url(url: str, store: VectorStore, module: str | None = None, progress=None) -> int:
    return ingest_document(load_url(url, module), store, progress)


def ingest_corpus(corpus_dir: Path, store: VectorStore, log=print) -> int:
    total = 0
    for path in iter_corpus_files(corpus_dir):
        n = ingest_file(path, store)
        log(f"  {n:4d} fragmentos  <- {path.relative_to(corpus_dir)}")
        total += n
    return total
