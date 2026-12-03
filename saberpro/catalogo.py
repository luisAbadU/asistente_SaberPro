"""Catálogo de módulos y competencias según las guías oficiales del Icfes (Saber Pro 2026-2).

Fuentes: Guía de orientación módulos genéricos 2026-2 (tablas 13, 19 y 24) y
Guía de orientación módulo Diseño de Software 2026-2.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Competencia:
    nombre: str
    porcentaje: int          # % aproximado de preguntas en el examen


@dataclass(frozen=True)
class Modulo:
    clave: str
    nombre: str
    preguntas_examen: int
    competencias: tuple[Competencia, ...]
    idioma: str = "español"
    genera_preguntas: bool = True      # False: solo orientación (p. ej. Comunicación Escrita)


MODULOS: dict[str, Modulo] = {
    "lectura_critica": Modulo(
        "lectura_critica", "Lectura Crítica", 35,
        (
            Competencia("Identifica y entiende los contenidos locales que conforman un texto", 26),
            Competencia("Comprende cómo se articulan las partes de un texto para darle un sentido global", 40),
            Competencia("Reflexiona a partir de un texto y evalúa su contenido", 34),
        ),
    ),
    "razonamiento_cuantitativo": Modulo(
        "razonamiento_cuantitativo", "Razonamiento Cuantitativo", 35,
        (
            Competencia("Interpretación y representación", 33),
            Competencia("Formulación y ejecución", 33),
            Competencia("Argumentación", 34),
        ),
    ),
    "competencias_ciudadanas": Modulo(
        "competencias_ciudadanas", "Competencias Ciudadanas", 35,
        (
            Competencia("Conocimientos", 30),
            Competencia("Argumentación", 20),
            Competencia("Multiperspectivismo", 30),
            Competencia("Pensamiento sistémico", 20),
        ),
    ),
    "ingles": Modulo(
        "ingles", "Inglés", 55,
        # El módulo de Inglés no se divide en competencias con porcentaje sino en 7 partes
        # y niveles del MCER (A-, A1, A2, B1, B+). Esta agrupación es propia del proyecto.
        (
            Competencia("Comprensión de lectura", 50),
            Competencia("Uso del lenguaje (gramática y vocabulario)", 50),
        ),
        idioma="inglés",
    ),
    "comunicacion_escrita": Modulo(
        "comunicacion_escrita", "Comunicación Escrita", 1,
        (
            Competencia("El planteamiento que se hace en el texto", 34),
            Competencia("La organización del texto", 33),
            Competencia("La forma de expresión", 33),
        ),
        genera_preguntas=False,
    ),
    "diseno_software": Modulo(
        "diseno_software", "Diseño de Software (específico)", 40,
        (
            Competencia("Identifica y formula un problema de diseño a partir del análisis de una situación "
                        "contextualizada, basado en información que puede ser incompleta, sobrante o incierta", 34),
            Competencia("Analiza alternativas de solución y selecciona la más adecuada teniendo en cuenta criterios "
                        "de tipo técnico, económico, financiero, social, ético y ambiental", 33),
            Competencia("Aplica los conocimientos de las matemáticas, las ciencias, la tecnología y las ciencias de la "
                        "ingeniería para especificar en forma detallada un producto tecnológico", 33),
        ),
    ),
}

DIFICULTADES = ("baja", "media", "alta")

# El cuadernillo estándar tiene 190 preguntas en 4 h 40 min (incluye cuestionario
# socioeconómico y un texto de Comunicación Escrita): ~1,5 min por pregunta.
MINUTOS_POR_PREGUNTA = 1.5


def modulos_con_preguntas() -> list[Modulo]:
    return [m for m in MODULOS.values() if m.genera_preguntas]


def get_modulo(clave: str) -> Modulo:
    if clave not in MODULOS:
        raise KeyError(f"Módulo desconocido: {clave}. Opciones: {', '.join(MODULOS)}")
    return MODULOS[clave]
