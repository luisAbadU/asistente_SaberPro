"""Cliente del LLM (Ollama) con salida estructurada y registro de trazas.

Cada llamada queda registrada en `Traza` (agente, duración, tokens), lo que
permite hacer seguimiento al flujo de trabajo de los agentes desde la interfaz.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Iterator, TypeVar

from pydantic import BaseModel, ValidationError

from .config import Settings

T = TypeVar("T", bound=BaseModel)


def schema_plano(schema: type[BaseModel]) -> dict:
    """JSON Schema sin $ref/$defs (más compatible con la salida estructurada de Ollama)."""
    raw = schema.model_json_schema()
    defs = raw.pop("$defs", {})

    def resolver(nodo):
        if isinstance(nodo, dict):
            if "$ref" in nodo:
                return resolver(defs[nodo["$ref"].split("/")[-1]])
            return {k: resolver(v) for k, v in nodo.items()}
        if isinstance(nodo, list):
            return [resolver(v) for v in nodo]
        return nodo

    return resolver(raw)


@dataclass
class Paso:
    agente: str
    accion: str
    segundos: float
    tokens: int = 0
    detalle: str = ""


@dataclass
class Traza:
    pasos: list[Paso] = field(default_factory=list)

    def agregar(self, paso: Paso) -> None:
        self.pasos.append(paso)

    @property
    def total_segundos(self) -> float:
        return round(sum(p.segundos for p in self.pasos), 1)

    def como_tabla(self) -> list[dict]:
        return [p.__dict__ for p in self.pasos]


class LLM:
    def __init__(self, settings: Settings, traza: Traza | None = None):
        import ollama

        self.settings = settings
        self.client = ollama.Client(host=settings.ollama_host)
        self.traza = traza if traza is not None else Traza()

    def _options(self, temperature: float | None, max_tokens: int | None) -> dict:
        opts = {
            "temperature": self.settings.temperature if temperature is None else temperature,
            "num_ctx": self.settings.num_ctx,
        }
        if max_tokens:
            opts["num_predict"] = max_tokens
        return opts

    def chat(self, system: str, user: str, *, agente: str = "llm", accion: str = "",
             temperature: float | None = None, max_tokens: int | None = None) -> str:
        t = time.time()
        resp = self.client.chat(
            model=self.settings.llm_model, think=False,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            options=self._options(temperature, max_tokens),
        )
        self.traza.agregar(Paso(agente, accion, round(time.time() - t, 1), resp.eval_count or 0))
        return resp.message.content.strip()

    def structured(self, system: str, user: str, schema: type[T], *, agente: str = "llm", accion: str = "",
                   temperature: float | None = None, max_tokens: int | None = None, reintentos: int = 1) -> T:
        """Llama al LLM obligándolo a responder con el JSON de `schema`."""
        ultimo_error = None
        limite = max_tokens
        for intento in range(reintentos + 1):
            t = time.time()
            resp = self.client.chat(
                model=self.settings.llm_model, think=False,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                format=schema_plano(schema),
                options=self._options(temperature, limite),
            )
            paso = Paso(agente, accion, round(time.time() - t, 1), resp.eval_count or 0)
            self.traza.agregar(paso)
            try:
                return schema.model_validate_json(resp.message.content)
            except ValidationError as e:
                ultimo_error = e
                cortado = limite and (resp.eval_count or 0) >= limite
                paso.detalle = "JSON cortado por límite de tokens" if cortado else "JSON inválido"
                if limite:
                    limite *= 2          # el siguiente intento tiene más espacio
        raise ValueError(f"El modelo no devolvió un JSON válido: {ultimo_error}")

    def stream(self, system: str, user: str, *, agente: str = "llm", accion: str = "",
               temperature: float | None = None) -> Iterator[str]:
        """Genera la respuesta por partes (para mostrarla mientras se escribe)."""
        t, tokens = time.time(), 0
        for part in self.client.chat(
            model=self.settings.llm_model, think=False, stream=True,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            options=self._options(temperature, None),
        ):
            tokens = part.eval_count or tokens
            yield part.message.content
        self.traza.agregar(Paso(agente, accion, round(time.time() - t, 1), tokens))
