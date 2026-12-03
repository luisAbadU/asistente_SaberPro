"""Historial de respuestas del estudiante (progreso por módulo y competencia)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .schemas import Pregunta


class Historial:
    def __init__(self, ruta: Path):
        self.ruta = Path(ruta)
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.registros: list[dict] = []
        if self.ruta.exists():
            self.registros = json.loads(self.ruta.read_text(encoding="utf-8"))

    def guardar(self) -> None:
        self.ruta.write_text(json.dumps(self.registros, ensure_ascii=False, indent=2), encoding="utf-8")

    def registrar(self, p: Pregunta, respuesta: str, origen: str, segundos: float | None = None) -> None:
        self.registros.append({
            "fecha": datetime.now().isoformat(timespec="seconds"),
            "pregunta_id": p.id,
            "modulo": p.modulo,
            "competencia": p.competencia,
            "dificultad": p.dificultad,
            "respuesta": respuesta,
            "correcta": respuesta == p.respuesta_correcta,
            "origen": origen,            # práctica | simulacro
            "segundos": segundos,
        })
        self.guardar()

    def reiniciar(self) -> None:
        self.registros = []
        self.guardar()
