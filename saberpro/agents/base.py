"""Utilidades comunes de los agentes."""
from __future__ import annotations

from ..rag.store import SearchResult

DOCS_TEORIA = ["marco_referencia", "guia_orientacion", "guia_especifica", "enlace", "documento"]
DOCS_EJEMPLOS = ["cuadernillo_ejemplos"]


def formatear_contexto(resultados: list[SearchResult], max_chars: int = 1200) -> str:
    """Convierte los fragmentos recuperados en un bloque numerado para el prompt."""
    bloques = []
    for i, r in enumerate(resultados, 1):
        texto = r.text if len(r.text) <= max_chars else r.text[:max_chars] + "..."
        bloques.append(f"[{i}] ({r.citation})\n{texto}")
    return "\n\n".join(bloques)


def citas(resultados: list[SearchResult]) -> list[str]:
    vistas, out = set(), []
    for r in resultados:
        if r.citation not in vistas:
            vistas.add(r.citation)
            out.append(r.citation)
    return out
