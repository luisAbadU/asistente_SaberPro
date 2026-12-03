"""Agente Evaluador/Explicador: califica la respuesta del estudiante y explica el error."""
from __future__ import annotations

from ..catalogo import get_modulo
from ..llm import LLM
from ..schemas import Letra, Pregunta, Retroalimentacion, RetroalimentacionLLM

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
