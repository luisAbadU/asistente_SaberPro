"""Evalúa el sistema con preguntas OFICIALES del Icfes: ¿cuántas resuelve bien con y sin RAG?

Uso:
  python -m scripts.extraer_icfes          # una vez: crea data/preguntas_icfes.json
  python -m scripts.evaluar_icfes          # ~20-30 min en una GTX 1650 (49 preguntas x 2 condiciones)
  python -m scripts.evaluar_icfes --limite 5   # prueba rápida

Se puede interrumpir con Ctrl+C y volver a ejecutar: continúa donde quedó.
Salidas: data/evaluacion_icfes.csv (detalle) y data/evaluacion_resumen.json (tabla para el informe).

Con RAG, el modelo solo consulta guías y marcos de referencia, nunca los cuadernillos
(que contienen estas mismas preguntas con su respuesta).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import time
from collections import defaultdict
from datetime import datetime

from saberpro.agents.evaluador import Resolutor
from saberpro.config import get_settings
from saberpro.llm import LLM, Traza
from saberpro.rag.loaders import MODULE_NAMES
from saberpro.rag.store import VectorStore
from saberpro.schemas import Opciones, Pregunta

CAMPOS = ["fecha", "modelo", "id", "modulo", "competencia", "condicion", "respuesta", "clave", "acierto",
          "segundos", "tokens", "fuentes", "razonamiento"]


def mcnemar_exacto(b: int, c: int) -> float:
    """p-valor bilateral de McNemar exacto (binomial) para pares discordantes b y c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def resumir(filas: list[dict]) -> dict:
    por = defaultdict(lambda: {"n": 0, "aciertos": 0, "segundos": 0.0})
    pares = defaultdict(dict)
    for f in filas:
        for clave in (f["modulo"], "total"):
            d = por[(clave, f["condicion"])]
            d["n"] += 1
            d["aciertos"] += f["acierto"] in (True, "True")
            d["segundos"] += float(f["segundos"])
        pares[f["id"]][f["condicion"]] = f["acierto"] in (True, "True")

    tabla = {}
    for (modulo, cond), d in sorted(por.items()):
        tabla.setdefault(modulo, {})[cond] = {
            "n": d["n"], "aciertos": d["aciertos"], "exactitud": round(d["aciertos"] / d["n"], 3),
            "segundos_promedio": round(d["segundos"] / d["n"], 1)}
    completos = [v for v in pares.values() if "sin_rag" in v and "con_rag" in v]
    b = sum(v["sin_rag"] and not v["con_rag"] for v in completos)   # solo acierta sin RAG
    c = sum(v["con_rag"] and not v["sin_rag"] for v in completos)   # solo acierta con RAG
    return {"por_modulo": tabla, "pares_completos": len(completos),
            "solo_sin_rag": b, "solo_con_rag": c, "mcnemar_p": round(mcnemar_exacto(b, c), 4)}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--condiciones", nargs="+", default=["sin_rag", "con_rag"], choices=["sin_rag", "con_rag"])
    p.add_argument("--limite", type=int, help="evaluar solo las primeras N preguntas de cada módulo")
    p.add_argument("--reiniciar", action="store_true", help="borrar resultados anteriores")
    args = p.parse_args()

    s = get_settings()
    datos = s.db_dir.parent
    preguntas_json = datos / "preguntas_icfes.json"
    if not preguntas_json.exists():
        raise SystemExit("Primero ejecuta:  python -m scripts.extraer_icfes")
    items = json.loads(preguntas_json.read_text(encoding="utf-8"))
    if args.limite:
        cuenta = defaultdict(int)
        items = [it for it in items if (cuenta.__setitem__(it["modulo"], cuenta[it["modulo"]] + 1)
                                        or cuenta[it["modulo"]] <= args.limite)]

    salida = datos / "evaluacion_icfes.csv"
    if args.reiniciar and salida.exists():
        salida.unlink()
    hechos = set()
    if salida.exists():
        hechos = {(f["id"], f["condicion"]) for f in csv.DictReader(open(salida, encoding="utf-8"))}
    nuevo = not salida.exists()
    archivo = open(salida, "a", newline="", encoding="utf-8")
    escritor = csv.DictWriter(archivo, fieldnames=CAMPOS)
    if nuevo:
        escritor.writeheader()

    store = VectorStore(s)
    pendientes = [(it, c) for it in items for c in args.condiciones if (it["id"], c) not in hechos]
    print(f"Modelo: {s.llm_model} | {len(items)} preguntas | {len(pendientes)} evaluaciones pendientes\n")
    t0 = time.time()
    try:
        for k, (it, cond) in enumerate(pendientes, 1):
            preg = Pregunta(contexto=it["contexto"], enunciado=it["enunciado"], opciones=Opciones(**it["opciones"]),
                            respuesta_correcta=it["respuesta_correcta"], explicacion="", modulo=it["modulo"],
                            competencia=it["competencia"], origen="icfes", id=it["id"])
            traza = Traza()
            t = time.time()
            try:
                r, fuentes = Resolutor(LLM(s, traza), store).resolver(preg, usar_rag=cond == "con_rag")
                respuesta, razon = r.respuesta, r.razonamiento
            except Exception as e:  # noqa: BLE001
                respuesta, razon, fuentes = "-", f"ERROR: {e}", []
            acierto = respuesta == it["respuesta_correcta"]
            escritor.writerow({
                "fecha": datetime.now().isoformat(timespec="seconds"), "modelo": s.llm_model, "id": it["id"],
                "modulo": it["modulo"], "competencia": it["competencia"], "condicion": cond,
                "respuesta": respuesta, "clave": it["respuesta_correcta"], "acierto": acierto,
                "segundos": round(time.time() - t, 1), "tokens": sum(x.tokens for x in traza.pasos),
                "fuentes": " ; ".join(fuentes), "razonamiento": razon[:400]})
            archivo.flush()
            print(f"[{k:3d}/{len(pendientes)}] {it['id']:<16} {cond:<8} {respuesta} (clave {it['respuesta_correcta']}) "
                  f"{'OK' if acierto else '--'}  {time.time() - t:4.1f} s")
    except KeyboardInterrupt:
        print("\nInterrumpido: lo hecho quedó guardado; vuelve a ejecutar para continuar.")
    finally:
        archivo.close()

    filas = list(csv.DictReader(open(salida, encoding="utf-8")))
    resumen = resumir(filas)
    resumen.update({"modelo": s.llm_model, "embeddings": s.embed_model, "top_k": s.top_k,
                    "fecha": datetime.now().isoformat(timespec="seconds")})
    (datos / "evaluacion_resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2),
                                                   encoding="utf-8")

    print(f"\n{'Módulo':<28}{'Sin RAG':>14}{'Con RAG':>14}")
    for modulo, conds in resumen["por_modulo"].items():
        nombre = "TOTAL" if modulo == "total" else MODULE_NAMES.get(modulo, modulo)
        celdas = [f"{conds[c]['aciertos']}/{conds[c]['n']} ({conds[c]['exactitud']:.0%})" if c in conds else "-"
                  for c in ("sin_rag", "con_rag")]
        print(f"{nombre:<28}{celdas[0]:>14}{celdas[1]:>14}")
    print(f"\nPreguntas que solo acierta sin RAG: {resumen['solo_sin_rag']} | solo con RAG: {resumen['solo_con_rag']} "
          f"| McNemar p = {resumen['mcnemar_p']}  (p < 0,05 = diferencia significativa)")
    print(f"Azar con 4 opciones: 25 %. Tiempo de esta corrida: {(time.time() - t0) / 60:.1f} min")
    print(f"Detalle: {salida}")


if __name__ == "__main__":
    main()
