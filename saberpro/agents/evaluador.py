"""Agente Evaluador/Explicador: califica la respuesta del estudiante y explica el error."""
from __future__ import annotations

from ..catalogo import get_modulo
from ..llm import LLM
from ..rag.store import VectorStore
from ..schemas import Letra, Pregunta, RespuestaLLM, Retroalimentacion, RetroalimentacionLLM
from .base import DOCS_TEORIA, citas, formatear_contexto

SYSTEM = """Eres un tutor cercano que prepara estudiantes para el examen Saber Pro.
Explica en español, en máximo 120 palabras, de forma clara y motivadora:
1) por qué la opción elegida por el estudiante es incorrecta (el error de razonamiento típico),
2) por qué la opción correcta sí lo es, citando el contexto.
En "consejo" da una estrategia concreta y breve para este tipo de pregunta.
Responde únicamente con el JSON solicitado."""


class Evaluador:
    def __init__(self, llm: LLM):
        self.llm = llm

    def retroalimentar(self, p: Pregunta, respuesta: Letra, explicar_aciertos: bool = False) -> Retroalimentacion:
        correcta = respuesta == p.respuesta_correcta
        base = dict(correcta=correcta, respuesta_estudiante=respuesta,
                    respuesta_correcta=p.respuesta_correcta, competencia=p.competencia)

        if correcta and not explicar_aciertos:
            # Sin llamar al LLM: se reutiliza la explicación validada (respuesta inmediata)
            return Retroalimentacion(**base, mensaje=f"¡Correcto! {p.explicacion}")

        prompt = (f"MÓDULO: {get_modulo(p.modulo).nombre} | COMPETENCIA: {p.competencia}\n\n"
                  f"{p.texto_para_resolver()}\n\n"
                  f"RESPUESTA CORRECTA: {p.respuesta_correcta}\n"
                  f"EXPLICACIÓN DE REFERENCIA: {p.explicacion}\n"
                  f"EL ESTUDIANTE RESPONDIÓ: {respuesta}")
        r = self.llm.structured(SYSTEM, prompt, RetroalimentacionLLM,
                                agente="Evaluador", accion="explicar error", temperature=0.4, max_tokens=500)
        return Retroalimentacion(**base, mensaje=r.mensaje, consejo=r.consejo)


SYSTEM_RESOLVER = """Eres un estudiante universitario experto que presenta el examen Saber Pro de Colombia.
Lee el contexto y la pregunta, analiza cada opción y elige la única respuesta correcta.
Responde únicamente con el JSON solicitado (razonamiento en máximo 60 palabras)."""

SYSTEM_RESOLVER_RAG = SYSTEM_RESOLVER + """
Además recibes FRAGMENTOS oficiales del Icfes que describen qué evalúa este tipo de pregunta.
Úsalos como guía para identificar qué se pide; la respuesta debe salir del contexto de la pregunta."""


class Resolutor:
    """Resuelve preguntas (oficiales o generadas) con o sin RAG. Se usa en la evaluación del sistema.

    Con RAG solo consulta guías y marcos de referencia: NUNCA los cuadernillos, que contienen
    las mismas preguntas oficiales con su respuesta (eso sería hacer trampa).
    """

    def __init__(self, llm: LLM, store: VectorStore | None = None):
        self.llm = llm
        self.store = store

    def resolver(self, p: Pregunta, usar_rag: bool) -> tuple[RespuestaLLM, list[str]]:
        fuentes: list[str] = []
        if usar_rag and self.store is not None:
            consulta = f"{get_modulo(p.modulo).nombre}: {p.competencia}. {p.enunciado}"
            resultados = self.store.search(consulta, k=self.store.settings.top_k, module=p.modulo,
                                           doc_types=DOCS_TEORIA)
            fuentes = citas(resultados)
            prompt = f"FRAGMENTOS OFICIALES:\n{formatear_contexto(resultados, 700)}\n\n{p.texto_para_resolver()}"
            system = SYSTEM_RESOLVER_RAG
        else:
            prompt, system = p.texto_para_resolver(), SYSTEM_RESOLVER
        r = self.llm.structured(system, prompt, RespuestaLLM, agente="Resolutor",
                                accion="con RAG" if usar_rag else "sin RAG", temperature=0.0, max_tokens=600)
        return r, fuentes
