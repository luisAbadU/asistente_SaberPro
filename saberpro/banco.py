"""Banco de preguntas validadas (archivo JSON).

Permite pregenerar preguntas para que el simulacro sea instantáneo.
"""
from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

from .schemas import Pregunta


class Banco:
    def __init__(self, ruta: Path):
        self.ruta = Path(ruta)
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.preguntas: list[Pregunta] = []
        if self.ruta.exists():
            data = json.loads(self.ruta.read_text(encoding="utf-8"))
            self.preguntas = [Pregunta(**d) for d in data]

    def guardar(self) -> None:
        self.ruta.write_text(
            json.dumps([p.model_dump() for p in self.preguntas], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def agregar(self, p: Pregunta) -> None:
        self.preguntas.append(p)
        self.guardar()

    def eliminar(self, pregunta_id: str) -> None:
        self.preguntas = [p for p in self.preguntas if p.id != pregunta_id]
        self.guardar()

    def muestra(self, n: int, modulos: list[str] | None = None) -> list[Pregunta]:
        pool = [p for p in self.preguntas if not modulos or p.modulo in modulos]
        return random.sample(pool, min(n, len(pool)))

    def conteo(self) -> Counter:
        return Counter(p.modulo for p in self.preguntas)

    def __len__(self) -> int:
        return len(self.preguntas)
