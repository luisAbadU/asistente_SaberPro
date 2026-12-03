"""Fachada que reúne los componentes y orquesta el flujo multiagente.

Flujo de generación (con trazabilidad):
  Generador -> Validador -> (si se rechaza) Generador con los problemas -> ... (máx. N intentos)
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable

from .agents.evaluador import Evaluador
from .agents.generador import Generador, PreguntaInvalida
from .agents.orientador import Orientador
from .agents.validador import Validador
from .banco import Banco
from .catalogo import get_modulo
from .config import Settings, get_settings
from .llm import LLM, Traza
from .rag.store import VectorStore
from .schemas import Letra, Pregunta, Retroalimentacion, Validacion


@dataclass
class Intento:
    numero: int
    pregunta: Pregunta | None
    validacion: Validacion | None
    error: str | None = None


@dataclass
class ResultadoGeneracion:
    pregunta: Pregunta | None
    intentos: list[Intento] = field(default_factory=list)
    traza: Traza = field(default_factory=Traza)

    @property
    def aprobada(self) -> bool:
        return self.pregunta is not None


class Asistente:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.store = VectorStore(self.settings)
        self.banco = Banco(self.settings.db_dir.parent / "banco_preguntas.json")

    def _llm(self, traza: Traza | None = None) -> LLM:
        return LLM(self.settings, traza)

    # ------------------------------------------------------------ orientación
    def orientador(self, traza: Traza | None = None) -> Orientador:
        return Orientador(self.store, self._llm(traza))

    # ------------------------------------------------------------ generación
    def generar_pregunta(self, modulo: str, competencia: str | None = None, dificultad: str = "media",
                         tema: str | None = None, max_intentos: int = 3, validar: bool = True,
                         estricto: bool = False,
                         al_evento: Callable[[str], None] | None = None) -> ResultadoGeneracion:
        info = get_modulo(modulo)
        if competencia is None:   # elegir según el peso oficial de cada competencia
            competencia = random.choices([c.nombre for c in info.competencias],
                                         weights=[c.porcentaje for c in info.competencias])[0]
        avisar = al_evento or (lambda _msg: None)
        resultado = ResultadoGeneracion(pregunta=None)
        llm = self._llm(resultado.traza)
        generador, validador = Generador(self.store, llm), Validador(llm, estricto)

        problemas: list[str] = []
        respaldo: Pregunta | None = None
        for n in range(1, max_intentos + 1):
            avisar(f"Intento {n}: el Generador está redactando la pregunta...")
            try:
                p = generador.generar(modulo, competencia, dificultad, tema, problemas or None)
            except PreguntaInvalida as e:
                resultado.intentos.append(Intento(n, None, Validacion(aprobada=False, problemas=e.problemas)))
                problemas = e.problemas
                avisar(f"Intento {n}: rechazada por reglas de cálculo -> {e}")
                continue
            except Exception as e:  # noqa: BLE001  (JSON inválido, error de conexión...)
                resultado.intentos.append(Intento(n, None, None, str(e)))
                avisar(f"Intento {n}: error al generar ({e}).")
                continue
            if not validar:
                resultado.intentos.append(Intento(n, p, None))
                resultado.pregunta = p
                return resultado

            avisar(f"Intento {n}: el Validador está revisando la pregunta (sin ver la clave)...")
            try:
                v = validador.validar(p)
            except Exception as e:  # noqa: BLE001
                resultado.intentos.append(Intento(n, p, None, f"Validador: {e}"))
                avisar(f"Intento {n}: el validador falló ({str(e)[:80]}); se genera otra pregunta.")
                problemas = []
                continue
            resultado.intentos.append(Intento(n, p, v))
            if v.aprobada and not v.advertencias:
                avisar(f"Intento {n}: pregunta aprobada.")
                resultado.pregunta = p
                return resultado
            if v.aprobada:
                # Clave correcta pero posible ambigüedad: se guarda como respaldo y,
                # si quedan intentos, se pide una versión más clara.
                respaldo = respaldo or p
                if n == max_intentos:
                    break
                problemas = v.advertencias
                avisar(f"Intento {n}: clave correcta, pero hay advertencia ({v.advertencias[0]}). Se intenta mejorar.")
                continue
            problemas = v.problemas
            avisar(f"Intento {n}: rechazada -> {'; '.join(v.problemas)}")
        if respaldo is not None:
            avisar("Se usa la mejor versión: clave verificada, con advertencia de posible ambigüedad.")
            resultado.pregunta = respaldo
        return resultado

    # ------------------------------------------------------------ evaluación
    def retroalimentar(self, p: Pregunta, respuesta: Letra, traza: Traza | None = None,
                       explicar_aciertos: bool = False) -> Retroalimentacion:
        return Evaluador(self._llm(traza)).retroalimentar(p, respuesta, explicar_aciertos)
