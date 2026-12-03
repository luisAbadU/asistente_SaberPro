"""Fragmentación (chunking) del texto.

Se divide por párrafos y, si un párrafo es demasiado largo, por oraciones.
Los fragmentos se arman hasta `chunk_size` caracteres y se solapan
`chunk_overlap` caracteres para no cortar ideas a la mitad.
Cada fragmento conserva el número de página para poder citar la fuente.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from .loaders import Document

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?:;])\s+")


@dataclass
class Chunk:
    id: str
    text: str
    metadata: dict


def _split_long(paragraph: str, size: int) -> list[str]:
    """Parte un párrafo largo por oraciones (y por caracteres si hace falta)."""
    pieces, current = [], ""
    for sentence in _SENTENCE_SPLIT.split(paragraph):
        while len(sentence) > size:                       # oración gigantesca
            pieces.append(sentence[:size])
            sentence = sentence[size:]
        if len(current) + len(sentence) + 1 > size and current:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        pieces.append(current)
    return pieces


def split_text(text: str, size: int = 1000, overlap: int = 150) -> list[str]:
    if size <= 0:
        raise ValueError("chunk_size debe ser mayor que 0")
    overlap = max(0, min(overlap, size // 2))

    units: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        para = re.sub(r"\s*\n\s*", " ", para).strip()
        if not para:
            continue
        units.extend(_split_long(para, size) if len(para) > size else [para])

    chunks, current = [], ""
    for unit in units:
        if current and len(current) + len(unit) + 2 > size:
            chunks.append(current)
            tail = current[-overlap:] if overlap else ""
            # empezar el solapamiento en un límite de palabra
            if tail and " " in tail:
                tail = tail[tail.index(" ") + 1:]
            current = f"{tail}\n{unit}".strip() if tail else unit
        else:
            current = f"{current}\n\n{unit}".strip() if current else unit
    if current:
        chunks.append(current)
    return chunks


def chunk_document(doc: Document, size: int = 1000, overlap: int = 150, min_chars: int = 80) -> list[Chunk]:
    chunks: list[Chunk] = []
    for page in doc.pages:
        for i, text in enumerate(split_text(page.text, size, overlap)):
            letters = sum(ch.isalpha() for ch in text)
            if len(text) < min_chars or letters / len(text) < 0.5:   # restos sin contenido útil
                continue
            uid = hashlib.sha1(f"{doc.source}|{page.number}|{i}|{text[:50]}".encode()).hexdigest()[:16]
            chunks.append(Chunk(
                id=uid,
                text=text,
                metadata={**doc.metadata, "source": doc.source, "page": page.number, "chunk": i},
            ))
    return chunks
