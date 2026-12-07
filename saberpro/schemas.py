"""Esquemas de datos (Pydantic).

Los esquemas `*LLM` se envían a Ollama como formato de salida estructurada:
el modelo queda obligado a responder con ese JSON (primer guardrail).
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Letra = Literal["A", "B", "C", "D"]


# ------------------------------------------------------------ salidas del LLM

class Opciones(BaseModel):
    A: str
    B: str
    C: str
    D: str


class PreguntaLLM(BaseModel):
    """Lo que el agente Generador debe producir."""
    contexto: str = Field(description="Texto o situación original sobre el que se basa la pregunta")
    enunciado: str = Field(description="La pregunta o tarea")
    opciones: Opciones
    respuesta_correcta: Letra
    explicacion: str = Field(description="Por qué la correcta es correcta y por qué cada distractor es incorrecto")


class VariableLLM(BaseModel):
    nombre: str = Field(description="Nombre corto en snake_case, p. ej. ventas_2019")
    valor: float = Field(description="Valor numérico EXACTO tal como aparece en el contexto")


class DistractorLLM(BaseModel):
    error: str = Field(description="Error típico que comete un estudiante (una frase)")
    formula: str = Field(description="Fórmula con ese error, usando solo los nombres de las variables")


class PreguntaCuantLLM(BaseModel):
    """Razonamiento Cuantitativo: el LLM plantea, el código calcula."""
    contexto: str = Field(description="Situación con los datos (puede incluir una tabla markdown). Sin fórmulas.")
    enunciado: str
    variables: list[VariableLLM]
    formula_correcta: str = Field(description="Fórmula que responde exactamente la pregunta")
    procedimiento: str = Field(description="Explicación del razonamiento correcto, sin el resultado final")
    distractores: list[DistractorLLM] = Field(description="Exactamente 3 errores típicos")
    unidad: str = Field(description="Unidad del resultado: $, %, personas, kg, etc. Vacío si no tiene")
    decimales: int = Field(description="Número de decimales para mostrar el resultado (0 a 2)")


class FormulaIndependienteLLM(BaseModel):
    """El Validador plantea su propia fórmula sin ver la del Generador."""
    razonamiento: str = Field(description="Qué pide exactamente la pregunta y cómo se calcula (máximo 60 palabras)")
    formula: str = Field(description="Fórmula usando solo los nombres de las variables dadas")


class CoherenciaLLM(BaseModel):
    razon: str = Field(description="Análisis breve (máximo 60 palabras)")
    formula_responde_la_pregunta: bool
    pregunta_clara: bool


class VeredictoOpcion(BaseModel):
    razon: str = Field(description="Por qué es correcta o incorrecta según el contexto (máximo 30 palabras)")
    correcta: bool


class ResolucionLLM(BaseModel):
    """El agente Validador juzga cada opción por separado, sin conocer la clave."""
    A: VeredictoOpcion
    B: VeredictoOpcion
    C: VeredictoOpcion
    D: VeredictoOpcion


class RespuestaLLM(BaseModel):
    """El agente resuelve una pregunta (se usa para evaluar el sistema con preguntas oficiales)."""
    razonamiento: str = Field(description="Análisis breve de las opciones (máximo 60 palabras)")
    respuesta: Letra


class RetroalimentacionLLM(BaseModel):
    mensaje: str
    consejo: str


# ------------------------------------------------------------ objetos de la app

class Pregunta(PreguntaLLM):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:10])
    modulo: str
    competencia: str
    dificultad: str = "media"
    fuentes: list[str] = Field(default_factory=list)
    origen: Literal["generada", "icfes"] = "generada"
    calculo: dict | None = None      # trazabilidad de preguntas cuantitativas (fórmulas y valores)
    creada: str = Field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def texto_para_resolver(self) -> str:
        o = self.opciones
        return (f"CONTEXTO:\n{self.contexto}\n\nPREGUNTA: {self.enunciado}\n"
                f"A. {o.A}\nB. {o.B}\nC. {o.C}\nD. {o.D}")


class Validacion(BaseModel):
    aprobada: bool
    problemas: list[str] = Field(default_factory=list)
    advertencias: list[str] = Field(default_factory=list)
    respuesta_modelo: str | None = None
    razonamiento: str | None = None


class Retroalimentacion(BaseModel):
    correcta: bool
    respuesta_estudiante: Letra
    respuesta_correcta: Letra
    mensaje: str
    consejo: str = ""
    competencia: str = ""


class Respuesta(BaseModel):
    texto: str
    fuentes: list[str] = Field(default_factory=list)
