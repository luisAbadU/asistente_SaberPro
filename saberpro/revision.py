"""Revisión humana del banco de preguntas (evaluación de calidad para el caso de estudio).

Para cada pregunta generada, una persona registra:
- si la clave marcada es correcta (sí / no / dudosa),
- si la pregunta evalúa la competencia indicada (pertinencia),
- una calificación de calidad de 1 a 5 y un comentario.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from .schemas import Pregunta

ESCALA_CALIDAD = {
    1: "Inservible: errores graves o sin sentido",
    2: "Deficiente: confusa o con distractores absurdos",
    3: "Aceptable: sirve, pero necesita ajustes",
    4: "Buena: clara y bien construida",
    5: "Excelente: comparable a una pregunta oficial",
}


class Revision:
    def __init__(self, ruta: Path):
        self.ruta = Path(ruta)
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.datos: dict[str, dict] = {}
        if self.ruta.exists():
            self.datos = json.loads(self.ruta.read_text(encoding="utf-8"))

    def guardar(self, pregunta_id: str, clave: str, pertinente: str, calidad: int, comentario: str = "") -> None:
        self.datos[pregunta_id] = {"clave": clave, "pertinente": pertinente, "calidad": int(calidad),
                                   "comentario": comentario.strip(),
                                   "fecha": datetime.now().isoformat(timespec="seconds")}
        self.ruta.write_text(json.dumps(self.datos, ensure_ascii=False, indent=2), encoding="utf-8")

    def get(self, pregunta_id: str) -> dict | None:
        return self.datos.get(pregunta_id)

    def resumen(self, preguntas: list[Pregunta]) -> dict:
        """Métricas por módulo y totales, solo sobre preguntas del banco que ya fueron revisadas."""
        grupos: dict[str, list[dict]] = defaultdict(list)
        for p in preguntas:
            r = self.datos.get(p.id)
            if r:
                grupos[p.modulo].append(r)
                grupos["total"].append(r)

        def metricas(rs: list[dict]) -> dict:
            n = len(rs)
            return {
                "revisadas": n,
                "clave_correcta": sum(r["clave"] == "sí" for r in rs),
                "clave_incorrecta": sum(r["clave"] == "no" for r in rs),
                "clave_dudosa": sum(r["clave"] == "dudosa" for r in rs),
                "pct_clave_correcta": round(sum(r["clave"] == "sí" for r in rs) / n, 3) if n else None,
                "pct_pertinente": round(sum(r["pertinente"] == "sí" for r in rs) / n, 3) if n else None,
                "calidad_promedio": round(sum(r["calidad"] for r in rs) / n, 2) if n else None,
            }

        out = {m: metricas(rs) for m, rs in grupos.items()}
        out.setdefault("total", metricas([]))
        out["total"]["en_banco"] = len(preguntas)
        return out
