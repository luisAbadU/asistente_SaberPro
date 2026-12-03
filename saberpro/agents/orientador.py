"""Agente Orientador: responde dudas sobre el examen usando solo los documentos (RAG)."""
from __future__ import annotations

from typing import Iterator

from ..llm import LLM
from ..rag.store import VectorStore
from ..schemas import Respuesta
from .base import DOCS_TEORIA, citas, formatear_contexto

SYSTEM = """Eres el orientador del asistente Saber Pro. Respondes dudas sobre la estructura, módulos,
competencias, tiempos y estrategias de preparación del examen Saber Pro de Colombia.

Reglas:
- Responde SOLO con la información de los FRAGMENTOS. Si no está, di: "No encontré esa información en los
  documentos cargados" y sugiere consultar www.icfes.gov.co.
- Cita los fragmentos usados con su número entre corchetes, por ejemplo [1].
- Si la pregunta no tiene relación con Saber Pro o la preparación académica, indícalo amablemente y no la respondas.
- Responde en español, claro y breve (máximo 200 palabras)."""


class Orientador:
    def __init__(self, store: VectorStore, llm: LLM):
        self.store = store
        self.llm = llm

    def _prompt(self, pregunta: str, modulo: str | None):
        resultados = self.store.search(pregunta, module=modulo, doc_types=DOCS_TEORIA)
        return resultados, f"FRAGMENTOS:\n{formatear_contexto(resultados)}\n\nPREGUNTA DEL ESTUDIANTE: {pregunta}"

    def responder(self, pregunta: str, modulo: str | None = None) -> Respuesta:
        resultados, prompt = self._prompt(pregunta, modulo)
        texto = self.llm.chat(SYSTEM, prompt, agente="Orientador", accion="responder", temperature=0.2)
        return Respuesta(texto=texto, fuentes=citas(resultados))

    def responder_stream(self, pregunta: str, modulo: str | None = None) -> tuple[Iterator[str], list[str]]:
        resultados, prompt = self._prompt(pregunta, modulo)
        return (self.llm.stream(SYSTEM, prompt, agente="Orientador", accion="responder", temperature=0.2),
                citas(resultados))
