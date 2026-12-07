"""Agente Generador: crea preguntas tipo Saber Pro ancladas a los documentos oficiales.

Flujo:
 1. Recupera del marco de referencia / guía lo que dice la competencia (afirmaciones, evidencias).
 2. Recupera 1 fragmento de un cuadernillo oficial del mismo módulo como ejemplo de estilo.
 3. Pide al LLM una pregunta nueva en JSON estructurado (PreguntaLLM).
"""
from __future__ import annotations

import random

from ..catalogo import get_modulo
from ..llm import LLM
from ..rag.store import VectorStore
import re

from ..calculo import ErrorCalculo, aparece_en_texto, evaluar, formatear
from ..schemas import Opciones, Pregunta, PreguntaCuantLLM, PreguntaLLM
from .base import DOCS_EJEMPLOS, DOCS_TEORIA, citas, formatear_contexto

SYSTEM = """Eres un experto del Icfes en diseño de ítems para el examen Saber Pro de Colombia.
Construyes preguntas de selección múltiple con única respuesta siguiendo el Diseño Centrado en Evidencias.

Reglas obligatorias:
- El CONTEXTO es un texto o situación ORIGINAL escrito por ti (no copies textos del Icfes).
- La pregunta debe evaluar exactamente la competencia indicada, apoyándote en la información oficial dada.
- Exactamente cuatro opciones (A, B, C, D) de longitud similar y sin "todas las anteriores" ni "ninguna".
- UNA sola opción es correcta y debe poder justificarse SOLO con el contexto.
- Los distractores son plausibles (errores típicos de un estudiante) pero FALSOS según el contexto:
  contradicen el texto, afirman algo que el texto no dice, invierten una relación causa-efecto,
  generalizan en exceso o confunden detalles. NUNCA uses como distractor una afirmación verdadera
  pero "incompleta" o "menos precisa": eso vuelve ambigua la pregunta.
- Antes de responder, verifica mentalmente que cada distractor sea falso por una razón concreta del contexto.
- La opción correcta no debe repetir literalmente frases del contexto.
- El contexto presenta SOLO la situación: no incluyas resúmenes, interpretaciones ni pistas de la respuesta.
- En la explicación (máximo 120 palabras) justifica la correcta y di en una frase por qué falla CADA distractor (A, B, C y D).
- Responde únicamente con el JSON solicitado."""

PISTAS_MODULO = {
    "lectura_critica": "Usa un texto continuo (argumentativo, expositivo o literario) de 120 a 200 palabras.",
    "razonamiento_cuantitativo": ("Plantea una situación cotidiana con datos numéricos (tabla en formato markdown, "
                                  "porcentajes, tasas, promedios, proporciones). NO escribas fórmulas ni el procedimiento "
                                  "en el contexto. Las opciones son resultados numéricos o conclusiones breves (no "
                                  "descripciones de procedimientos). Los distractores corresponden a errores de cálculo "
                                  "típicos. Calcula la respuesta dos veces y verifica que sea exacta."),
    "competencias_ciudadanas": ("Plantea una situación social, política o de convivencia en Colombia; cuando aplique, "
                                "apóyate en la Constitución Política de 1991."),
    "ingles": "Write the context, question and options in ENGLISH (CEFR level A2-B1). The explanation in Spanish.",
    "diseno_software": ("Plantea un caso de una organización que necesita un sistema de información (requerimientos, "
                        "modelado, arquitectura, estructuras de datos o casos de uso)."),
}

class PreguntaInvalida(ValueError):
    """La pregunta generada no cumple las reglas; `problemas` se devuelve al Generador."""

    def __init__(self, problemas: list[str]):
        super().__init__("; ".join(problemas))
        self.problemas = problemas


SYSTEM_CUANT = """Eres un experto del Icfes en ítems de Razonamiento Cuantitativo para Saber Pro (Colombia).
Tú PLANTEAS la pregunta; un programa hará los cálculos. NO calcules resultados.

Reglas:
- "contexto": situación cotidiana con datos (texto o tabla markdown). Sin fórmulas ni resultados, y SIN
  mostrar los nombres de las variables (escribe "el costo de la reparación", no "costo_estructura").
- "variables": cada dato que usa la fórmula, con nombre snake_case y su valor EXACTO tal como aparece en el
  contexto (si el contexto dice "15 %", el valor es 15; si dice "$3.500.000", el valor es 3500000).
- "formula_correcta": responde EXACTAMENTE lo que pregunta el enunciado. Usa solo nombres de variables,
  números, + - * / ** ( ) y las funciones abs, min, max, round, sqrt, ceil (redondear hacia arriba)
  y floor (hacia abajo). Toda variable de la fórmula debe estar declarada en "variables".
- "distractores": exactamente 3 errores típicos de estudiantes (dividir entre el valor equivocado, olvidar
  multiplicar por 100, usar un dato de otra fila, sumar en vez de restar, no hacer un paso...),
  cada uno con su fórmula. Deben producir resultados distintos entre sí y distintos del correcto.
- "procedimiento": explica el razonamiento correcto sin dar el número final.
- "unidad" del resultado ($, %, personas, km...) y "decimales" (0, 1 o 2; usa 0 si el resultado es entero).
- El enunciado debe tener una sola interpretación posible. Prefiere problemas claros de 2 a 3 operaciones;
  evita encadenar porcentajes de porcentajes o descuentos sobre subtotales.
- Los distractores deben ser creíbles: del mismo orden de magnitud que la respuesta y nunca iguales a un dato
  del enunciado.
- Ojo con las trampas: "porcentaje de disminución" = lo que disminuyó / valor inicial (no lo que queda);
  "variación porcentual" se calcula respecto al valor inicial. La fórmula debe calcular lo que dice el enunciado.

Ejemplo del formato (no lo copies):
{"contexto": "Una tienda vendió 120 unidades en enero y 150 en febrero.",
 "enunciado": "¿En qué porcentaje aumentaron las ventas de enero a febrero?",
 "variables": [{"nombre": "enero", "valor": 120}, {"nombre": "febrero", "valor": 150}],
 "formula_correcta": "(febrero - enero) / enero * 100",
 "procedimiento": "La variación porcentual se calcula respecto al valor inicial (enero).",
 "distractores": [{"error": "Dividir entre el valor final", "formula": "(febrero - enero) / febrero * 100"},
                  {"error": "Dar la diferencia absoluta como porcentaje", "formula": "febrero - enero"},
                  {"error": "No restar el 100 % inicial", "formula": "febrero / enero * 100"}],
 "unidad": "%", "decimales": 1}
Responde únicamente con el JSON solicitado."""

TAREA_CUANT = {
    "Interpretación y representación": "La tarea es leer, comparar o transformar información de la tabla o del texto.",
    "Formulación y ejecución": "La tarea es resolver un problema que requiere plantear una estrategia de 2 o más pasos.",
    "Argumentación": ("El contexto incluye una afirmación de una persona sobre los datos; la pregunta pide el valor "
                      "real que permite validarla o refutarla."),
}


def _sustituir(formula: str, variables: dict[str, float]) -> str:
    for nombre in sorted(variables, key=len, reverse=True):
        v = variables[nombre]
        txt = formatear(v, "", 0 if v == int(v) else 2)
        formula = re.sub(rf"\b{re.escape(nombre)}\b", txt, formula)
    return formula


NIVEL = {
    "baja": "Dificultad baja: la respuesta se encuentra de forma casi directa (1 operación o lectura).",
    "media": "Dificultad media: exige relacionar dos o más partes de la información.",
    "alta": "Dificultad alta: exige inferencia, evaluación crítica o varios pasos de razonamiento.",
}


class Generador:
    def __init__(self, store: VectorStore, llm: LLM):
        self.store = store
        self.llm = llm

    def recuperar(self, modulo: str, competencia: str, tema: str | None = None):
        nombre = get_modulo(modulo).nombre
        consulta = f"{nombre}: {competencia}. Evidencias y tareas que evalúa. {tema or ''}"
        teoria = self.store.search(consulta, k=self.store.settings.top_k, module=modulo, doc_types=DOCS_TEORIA)
        ejemplos = self.store.search(f"pregunta de {nombre} {tema or competencia}", k=3,
                                     module=modulo, doc_types=DOCS_EJEMPLOS)
        ejemplo = [random.choice(ejemplos)] if ejemplos else []
        return teoria, ejemplo

    def generar(self, modulo: str, competencia: str, dificultad: str = "media",
                tema: str | None = None, problemas_previos: list[str] | None = None) -> Pregunta:
        if modulo == "razonamiento_cuantitativo":
            return self.generar_cuantitativa(competencia, dificultad, tema, problemas_previos)
        info = get_modulo(modulo)
        teoria, ejemplo = self.recuperar(modulo, competencia, tema)

        prompt = [
            f"MÓDULO: {info.nombre}",
            f"COMPETENCIA A EVALUAR: {competencia}",
            NIVEL.get(dificultad, NIVEL["media"]),
            PISTAS_MODULO.get(modulo, ""),
        ]
        if tema:
            prompt.append(f"TEMA DEL CONTEXTO: {tema}")
        prompt.append(f"\nINFORMACIÓN OFICIAL DEL ICFES SOBRE ESTA COMPETENCIA:\n{formatear_contexto(teoria)}")
        if ejemplo:
            prompt.append("\nFRAGMENTO DE UN CUADERNILLO OFICIAL (solo como referencia de estilo, NO lo copies):\n"
                          + formatear_contexto(ejemplo, max_chars=900))
        if problemas_previos:
            prompt.append("\nUN INTENTO ANTERIOR FUE RECHAZADO POR ESTOS PROBLEMAS, EVÍTALOS:\n- "
                          + "\n- ".join(problemas_previos))
        prompt.append("\nGenera UNA pregunta nueva en el formato JSON indicado.")

        salida = self.llm.structured(SYSTEM, "\n".join(prompt), PreguntaLLM,
                                     agente="Generador", accion=f"generar ({info.nombre})", max_tokens=1500)
        return Pregunta(**salida.model_dump(), modulo=modulo, competencia=competencia,
                        dificultad=dificultad, fuentes=citas(teoria))

    # ---------------------------------------------------- Razonamiento Cuantitativo
    def generar_cuantitativa(self, competencia: str, dificultad: str = "media", tema: str | None = None,
                             problemas_previos: list[str] | None = None) -> Pregunta:
        """El LLM plantea fórmulas; el código calcula opciones y clave (clave garantizada)."""
        modulo = "razonamiento_cuantitativo"
        teoria, ejemplo = self.recuperar(modulo, competencia, tema)
        prompt = [f"COMPETENCIA: {competencia}", TAREA_CUANT.get(competencia, ""), NIVEL.get(dificultad, NIVEL["media"])]
        if tema:
            prompt.append(f"TEMA DEL CONTEXTO: {tema}")
        prompt.append(f"\nINFORMACIÓN OFICIAL DEL ICFES SOBRE ESTA COMPETENCIA:\n{formatear_contexto(teoria, 800)}")
        if problemas_previos:
            prompt.append("\nUN INTENTO ANTERIOR FUE RECHAZADO POR ESTOS PROBLEMAS, EVÍTALOS:\n- "
                          + "\n- ".join(problemas_previos))
        prompt.append("\nPlantea UNA pregunta nueva en el formato JSON indicado.")

        q = self.llm.structured(SYSTEM_CUANT, "\n".join(prompt), PreguntaCuantLLM,
                                agente="Generador", accion="plantear (Razonamiento Cuantitativo)", max_tokens=1600)

        problemas: list[str] = []
        variables = {v.nombre.strip(): v.valor for v in q.variables}
        for nombre, valor in variables.items():
            if not aparece_en_texto(valor, q.contexto):
                problemas.append(f"El dato {nombre}={valor:g} no aparece en el contexto.")
        if len(q.distractores) != 3:
            problemas.append(f"Se pidieron 3 distractores y llegaron {len(q.distractores)}.")
        if re.search(r"[=]|\\frac|\$\$", q.contexto):
            problemas.append("El contexto no debe incluir fórmulas.")

        formulas = [q.formula_correcta] + [d.formula for d in q.distractores[:3]]
        valores = []
        for f in formulas:
            try:
                valores.append(evaluar(f, variables))
            except ErrorCalculo as e:
                problemas.append(str(e))
        if problemas:
            raise PreguntaInvalida(problemas)

        # Si el redondeo junta opciones distintas (6,25 y 6,67 -> "6"), se agregan decimales antes de rechazar
        decimales = max(0, min(int(q.decimales), 4))
        textos = [formatear(v, q.unidad, decimales) for v in valores]
        while len(set(textos)) < 4 and decimales < 3 and len({round(v, 6) for v in valores}) == 4:
            decimales += 1
            textos = [formatear(v, q.unidad, decimales) for v in valores]
        # comparar valores reales (no redondeados): 6,25 no es "igual" al dato 6
        triviales = [t for v, t in zip(valores[1:], textos[1:])
                     if any(abs(v - d) <= 1e-9 * max(1.0, abs(d)) for d in variables.values())]
        if len(triviales) > 1:   # uno puede ser un error típico ("quedarse con el dato"); dos es pobre
            raise PreguntaInvalida([f"Los distractores {', '.join(triviales)} son iguales a datos del enunciado: "
                                    "usa errores de cálculo creíbles."])
        if re.search(r"\b[a-z]+_[a-z0-9_]+\b", q.contexto):
            raise PreguntaInvalida(["El contexto muestra nombres de variables (con guion bajo); redáctalo en lenguaje natural."])
        if len(set(textos)) < 4:
            raise PreguntaInvalida(["Dos o más opciones dan el mismo resultado: usa errores típicos que den valores distintos."])
        if valores[0] < 0 and "%" not in q.unidad and q.unidad.strip() not in {"", "°C"}:
            raise PreguntaInvalida(["El resultado correcto es negativo para una cantidad que no puede serlo."])

        orden = list(range(4))
        random.shuffle(orden)
        letras = "ABCD"
        opciones = {letras[pos]: textos[i] for pos, i in enumerate(orden)}
        clave = letras[orden.index(0)]
        lineas = [f"{q.procedimiento} Cálculo: {_sustituir(q.formula_correcta, variables)} = {textos[0]}."]
        for pos, i in enumerate(orden):
            if i:
                lineas.append(f"{letras[pos]} ({textos[i]}): {q.distractores[i - 1].error}.")

        return Pregunta(
            contexto=q.contexto, enunciado=q.enunciado, opciones=Opciones(**opciones),
            respuesta_correcta=clave, explicacion=" ".join(lineas),
            modulo=modulo, competencia=competencia, dificultad=dificultad, fuentes=citas(teoria),
            calculo={"variables": variables, "formula_correcta": q.formula_correcta,
                     "distractores": [d.model_dump() for d in q.distractores], "unidad": q.unidad,
                     "decimales": decimales,
                     "valores": dict(zip(["correcta", "d1", "d2", "d3"], valores))},
        )
