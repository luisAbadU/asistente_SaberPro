"""Agente Validador: revisa cada pregunta antes de mostrarla (guardrail de calidad).

1. Reglas deterministas: opciones no vacías y distintas, contexto suficiente, etc.
2. Verificación "a ciegas" opción por opción: el LLM juzga cada opción como correcta o
   incorrecta según el contexto, SIN conocer la clave. Juzgar por separado evita que el modelo
   "escoja la menos mala" cuando ninguna es correcta.
   - Ninguna opción correcta          -> rechazada.
   - Una sola correcta distinta de la clave -> rechazada (clave mal marcada).
   - Más de una correcta              -> advertencia de ambigüedad (rechazo en modo estricto).
"""
from __future__ import annotations

import re

from ..llm import LLM
import math

from ..calculo import ErrorCalculo, evaluar, formatear
from ..schemas import CoherenciaLLM, FormulaIndependienteLLM, Pregunta, ResolucionLLM, Validacion

SYSTEM = """Eres un evaluador experto y exigente del examen Saber Pro.
Juzga CADA opción por separado: ¿es correcta como respuesta a la pregunta, según lo que dice el contexto?
- Marca correcta=true SOLO si el contexto la respalda de forma explícita o por inferencia directa y responde lo que se pregunta.
- Si la opción atribuye al texto algo que no dice, invierte relaciones, exagera o no responde la pregunta, es incorrecta.
- Puede haber cero, una o varias correctas: no estás obligado a escoger una.
- Si hay cálculos, hazlos y verifica el resultado.
Cada razón en máximo 30 palabras. Responde únicamente con el JSON solicitado."""


def _norm(t: str) -> str:
    return re.sub(r"\W+", " ", t.lower()).strip()


def reglas(p: Pregunta) -> list[str]:
    problemas = []
    opciones = p.opciones.model_dump()
    if any(not v.strip() for v in opciones.values()):
        problemas.append("Hay opciones vacías.")
    if len({_norm(v) for v in opciones.values()}) < 4:
        problemas.append("Hay opciones repetidas.")
    if any(re.search(r"todas las anteriores|ninguna de las anteriores|all of the above", v, re.I)
           for v in opciones.values()):
        problemas.append("Usa 'todas/ninguna de las anteriores'.")
    min_palabras = 25 if p.modulo == "razonamiento_cuantitativo" else 40
    if len(p.contexto.split()) < min_palabras:
        problemas.append(f"El contexto es muy corto (menos de {min_palabras} palabras).")
    if len(p.enunciado.split()) < 4:
        problemas.append("El enunciado es muy corto.")
    largos = sorted(len(v) for v in opciones.values())
    if p.calculo is None and largos[0] and largos[-1] / largos[0] > 4:
        problemas.append("Las opciones tienen longitudes muy desiguales (delata la respuesta).")
    return problemas


SYSTEM_CUANT = """Revisas preguntas de Razonamiento Cuantitativo de Saber Pro. La respuesta la calcula un
programa con la fórmula dada, así que NO revises la aritmética. Revisa:
1) ¿La fórmula calcula EXACTAMENTE lo que pide el enunciado, con los datos correctos del contexto?
2) ¿El enunciado es claro y tiene una sola interpretación razonable?
Razón en máximo 60 palabras. Responde únicamente con el JSON solicitado."""


SYSTEM_FORMULA = """Eres un experto en Razonamiento Cuantitativo de Saber Pro.
Lee el contexto y la pregunta, identifica EXACTAMENTE qué cantidad se pide y escribe la fórmula que la calcula.
Ojo con las trampas comunes: "porcentaje de disminución" es lo que disminuyó (no lo que queda);
"variación porcentual" se calcula respecto al valor inicial; "cuánto falta" no es "cuánto hay".
Usa SOLO los nombres de variables dados, números, + - * / ** ( ) y abs, min, max, round, sqrt, ceil, floor.
En "razonamiento" escribe máximo 50 palabras. No calcules el resultado.
Responde únicamente con el JSON solicitado."""


class Validador:
    """estricto=True también rechaza preguntas donde el validador ve más de una opción defendible.
    Por defecto eso queda como advertencia, porque un modelo de 4B tiende a marcar opciones de más."""

    def __init__(self, llm: LLM, estricto: bool = False):
        self.llm = llm
        self.estricto = estricto

    def validar(self, p: Pregunta) -> Validacion:
        problemas = reglas(p)
        if problemas:
            return Validacion(aprobada=False, problemas=problemas)
        if p.calculo:
            return self._validar_cuantitativa(p)

        r = self.llm.structured(SYSTEM, p.texto_para_resolver(), ResolucionLLM,
                                agente="Validador", accion="verificar opciones a ciegas",
                                temperature=0.0, max_tokens=900)
        veredictos = {letra: getattr(r, letra) for letra in "ABCD"}
        correctas = [letra for letra, v in veredictos.items() if v.correcta]
        razonamiento = " | ".join(f"{letra}: {'✔' if v.correcta else '✘'} {v.razon}" for letra, v in veredictos.items())
        advertencias = []
        if not correctas:
            problemas.append("Ninguna opción es correcta según el validador (la clave no está respaldada por el contexto).")
        elif len(correctas) == 1 and correctas[0] != p.respuesta_correcta:
            problemas.append(f"Clave dudosa: marcada {p.respuesta_correcta}, el validador considera correcta {correctas[0]}.")
        elif len(correctas) > 1:
            msg = f"Posible ambigüedad: opciones correctas según el validador {', '.join(correctas)}."
            if p.respuesta_correcta not in correctas:
                problemas.append(f"Clave dudosa: marcada {p.respuesta_correcta}, no está entre {', '.join(correctas)}.")
            else:
                (problemas if self.estricto else advertencias).append(msg)
        return Validacion(aprobada=not problemas, problemas=problemas, advertencias=advertencias,
                          respuesta_modelo=",".join(correctas) or "ninguna", razonamiento=razonamiento)

    def _validar_cuantitativa(self, p: Pregunta) -> Validacion:
        """Doble planteamiento: el Validador escribe su PROPIA fórmula sin ver la del Generador.
        Python evalúa ambas; si los resultados coinciden, la clave queda verificada."""
        c = p.calculo
        variables = c["variables"]
        self._vars = variables
        datos = "\n".join(f"- {k} = {v:g}" for k, v in variables.items())
        prompt = (f"CONTEXTO:\n{p.contexto}\n\nPREGUNTA: {p.enunciado}\n\n"
                  f"VARIABLES DISPONIBLES:\n{datos}\n\nEscribe la fórmula que responde la pregunta.")
        esperado = c["valores"]["correcta"]
        unidad, dec = c.get("unidad", ""), 2

        # Hasta 2 planteamientos independientes (el 2.º con algo de variación): basta con que uno
        # coincida con el del Generador. Que dos derivaciones distintas den el mismo número por azar
        # es muy improbable; en cambio, el validador de 4B a veces se equivoca en problemas de varios pasos.
        intentos_validos = []
        for temperatura in (0.0, 0.5):
            r = self._formula_propia(prompt, temperatura)
            if r is None:
                continue
            formula, razonamiento, propio = r
            intentos_validos.append(f"{formula} = {formatear(propio, unidad, dec)}")
            if math.isclose(propio, esperado, rel_tol=1e-3, abs_tol=1e-6):
                detalle = f"Validador: {formula} | Generador: {c['formula_correcta']} = {formatear(esperado, unidad, dec)}"
                return Validacion(aprobada=True, respuesta_modelo=p.respuesta_correcta + " (verificada)",
                                  razonamiento=f"{razonamiento} [{detalle}]")
        if not intentos_validos:
            return self._coherencia(p)      # respaldo si el validador no logra una fórmula válida

        problema = ("Los planteamientos no coinciden; simplifica la pregunta para que tenga una sola lectura. "
                    f"Validador: {' ; '.join(intentos_validos)} | "
                    f"Generador: {c['formula_correcta']} = {formatear(esperado, unidad, dec)}")
        return Validacion(aprobada=False, problemas=[problema], respuesta_modelo=intentos_validos[-1])

    def _formula_propia(self, prompt: str, temperatura: float):
        """Pide al LLM su propia fórmula y la evalúa. Devuelve (fórmula, razonamiento, valor) o None."""
        try:
            r = self.llm.structured(SYSTEM_FORMULA, prompt, FormulaIndependienteLLM, agente="Validador",
                                    accion="plantear fórmula independiente", temperature=temperatura, max_tokens=800)
            return r.formula, r.razonamiento, evaluar(r.formula, self._vars)
        except (ErrorCalculo, ValueError):
            return None

    def _coherencia(self, p: Pregunta) -> Validacion:
        c = p.calculo
        datos = ", ".join(f"{k} = {v:g}" for k, v in c["variables"].items())
        prompt = (f"CONTEXTO:\n{p.contexto}\n\nENUNCIADO: {p.enunciado}\n\n"
                  f"DATOS USADOS: {datos}\nFÓRMULA DE LA RESPUESTA: {c['formula_correcta']}  (unidad: {c['unidad']})")
        r = self.llm.structured(SYSTEM_CUANT, prompt, CoherenciaLLM, agente="Validador",
                                accion="revisar coherencia de la fórmula", temperature=0.0, max_tokens=500)
        problemas = []
        if not r.formula_responde_la_pregunta:
            problemas.append(f"La fórmula no responde exactamente la pregunta: {r.razon}")
        if not r.pregunta_clara:
            problemas.append(f"El enunciado es ambiguo: {r.razon}")
        return Validacion(aprobada=not problemas, problemas=problemas,
                          respuesta_modelo=p.respuesta_correcta + " (calculada)", razonamiento=r.razon)
