"""Extrae las preguntas liberadas de los cuadernillos oficiales del Icfes a JSON (con su clave oficial).

Uso:  python -m scripts.extraer_icfes
Salida: data/preguntas_icfes.json

- Lectura Crítica (formato 2026: "Pregunta N", contexto compartido "RESPONDA LAS PREGUNTAS...").
- Competencias Ciudadanas (formato 2018: preguntas numeradas "N.").
Razonamiento Cuantitativo se excluye: sus tablas y gráficas se pierden al extraer el texto del PDF.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from saberpro.config import get_settings

RUIDO = re.compile(r"^\s*(Cuadernillo de preguntas|Módulo Lectura Crítica|\d{1,3})\s*$")


def _limpiar(texto: str) -> str:
    lineas = [l.rstrip() for l in texto.splitlines() if not RUIDO.match(l)]
    t = "\n".join(lineas)
    t = re.sub(r"(\w)-\n(\w)", r"\1\2", t)
    t = re.sub(r"[ \t]+", " ", t)
    return t


def _una_linea(t: str) -> str:
    return re.sub(r"\s*\n\s*", " ", t).strip()


def extraer_lectura_critica(pdf: Path) -> list[dict]:
    import pymupdf

    with pymupdf.open(pdf) as doc:
        crudo = "\n".join(p.get_text() for p in doc)

    # Tabla de claves al final (sin limpiar: los números de posición son líneas sueltas)
    tabla = crudo[crudo.rfind("Tabla de respuestas correctas"):]
    tabla = re.sub(r"Cuadernillo de preguntas\nMódulo Lectura Crítica\n\d+\n", "", tabla)
    claves: dict[int, tuple[str, str]] = {}
    actual, afirmacion = None, []
    for linea in (l.strip() for l in tabla.splitlines()):
        if re.fullmatch(r"\d{1,2}", linea) and actual is None:
            actual, afirmacion = int(linea), []
        elif linea in {"A", "B", "C", "D"} and actual is not None:
            claves[actual] = (linea, " ".join(afirmacion))
            actual = None
        elif actual is not None and linea:
            afirmacion.append(linea)
    with pymupdf.open(pdf) as doc:   # sort=True: orden de lectura por posición (algunas páginas vienen desordenadas)
        texto = _limpiar("\n".join(p.get_text(sort=True) for p in doc))
    cuerpo = texto[:texto.rfind("Tabla de respuestas correctas")]

    # Bloques de contexto compartido
    grupos = []
    for m in re.finditer(r"RESPONDA LAS PREGUNTAS (\d+) (?:A|Y) (\d+)\s+DE ACUERDO\s+CON LA SIGUIENTE INFORMACIÓN",
                         cuerpo):
        grupos.append((int(m.group(1)), int(m.group(2)), m.end()))

    marcas = list(re.finditer(r"\n\s*Pregunta (\d+)\s*\n", cuerpo))
    preguntas = []
    for idx, m in enumerate(marcas):
        n = int(m.group(1))
        fin = marcas[idx + 1].start() if idx + 1 < len(marcas) else len(cuerpo)
        bloque = cuerpo[m.end():fin]
        # cortar un posible encabezado "RESPONDA..." del siguiente grupo que quedó dentro del bloque
        bloque = re.split(r"RESPONDA LAS PREGUNTAS", bloque)[0]
        partes = re.split(r"\n\s*([ABCD])\.\s+", "\n" + bloque)
        enunciado = _una_linea(partes[0])
        opciones = {partes[i]: _una_linea(partes[i + 1]) for i in range(1, len(partes) - 1, 2)}
        grupo = next((g for g in grupos if g[0] <= n <= g[1]), None)
        contexto = ""
        if grupo:
            primera = next(mm for mm in marcas if int(mm.group(1)) == grupo[0])
            contexto = cuerpo[grupo[2]:primera.start()].strip()
        if set(opciones) != set("ABCD") or n not in claves:
            print(f"  [omitida] pregunta {n}: opciones={sorted(opciones)} clave={'sí' if n in claves else 'no'}")
            continue
        preguntas.append({
            "id": f"icfes_lc_{n:02d}", "modulo": "lectura_critica", "numero": n,
            "competencia": claves[n][1], "contexto": contexto, "enunciado": enunciado,
            "opciones": opciones, "respuesta_correcta": claves[n][0],
            "fuente": f"{pdf.name}, pregunta {n}",
        })
    return preguntas


def extraer_numeradas(pdf: Path, modulo: str, prefijo: str) -> list[dict]:
    """Formato 2018: preguntas "N." con opciones "A." y tabla final "N <afirmación> <letra>"."""
    import pymupdf

    with pymupdf.open(pdf) as doc:
        texto = "\n".join(p.get_text(sort=True) for p in doc)
    texto = re.sub(r"[ \t]+", " ", texto)
    corte = texto.find("Información de cada pregunta")
    cuerpo, tabla = texto[:corte], texto[corte:]

    # Tabla de claves: líneas "N <afirmación> X" o "N X" con la afirmación en las líneas vecinas
    claves: dict[int, tuple[str, str]] = {}
    lineas = [l.strip() for l in tabla.splitlines() if l.strip()]
    for i, l in enumerate(lineas):
        m = re.fullmatch(r"(\d{1,2})\s+(.*?)\s*([ABCD])", l)
        if m:
            afirm = m.group(2) or f"{lineas[i - 1]} {lineas[i + 1] if i + 1 < len(lineas) else ''}"
            claves[int(m.group(1))] = (m.group(3), afirm.strip())

    # Quitar pies de página y encabezados
    cuerpo = re.sub(r"(?m)^\s*(Módulo de [^\n]*\d+|\d{1,2}|ciudadanas|MÓDULO DE|COMPETENCIAS CIUDADANAS)\s*$", "", cuerpo)
    marcas = list(re.finditer(r"(?m)^\s*(\d{1,2})\.\s", cuerpo))
    preguntas, esperado = [], 1
    for idx, m in enumerate(marcas):
        n = int(m.group(1))
        if n != esperado:        # descarta números que no son de pregunta
            continue
        esperado += 1
        fin = next((mm.start() for mm in marcas[idx + 1:] if int(mm.group(1)) == n + 1), len(cuerpo))
        partes = re.split(r"\n\s*([ABCD])\.\s", "\n" + cuerpo[m.end():fin])
        tallo = _una_linea(partes[0])
        opciones = {partes[i]: _una_linea(partes[i + 1]) for i in range(1, len(partes) - 1, 2)}
        oraciones = re.split(r"(?<=[.”\"])\s+(?=[A-ZÁÉÍÓÚ¿“])", tallo)
        enunciado = oraciones[-1] if len(oraciones) > 1 else tallo
        contexto = " ".join(oraciones[:-1]) if len(oraciones) > 1 else ""
        if set(opciones) != set("ABCD") or n not in claves:
            print(f"  [omitida] {modulo} {n}: opciones={sorted(opciones)} clave={'sí' if n in claves else 'no'}")
            continue
        preguntas.append({
            "id": f"icfes_{prefijo}_{n:02d}", "modulo": modulo, "numero": n, "competencia": claves[n][1],
            "contexto": contexto, "enunciado": enunciado, "opciones": opciones,
            "respuesta_correcta": claves[n][0], "fuente": f"{pdf.name}, pregunta {n}",
        })
    return preguntas


def main() -> None:
    s = get_settings()
    salida = s.db_dir.parent / "preguntas_icfes.json"
    pdf = next(Path(s.corpus_dir).rglob("cuadernillo-lectura-critica*.pdf"))
    preguntas = extraer_lectura_critica(pdf)
    print(f"Lectura Crítica: {len(preguntas)} preguntas extraídas de {pdf.name}")

    cc = next(Path(s.corpus_dir).rglob("*competencias_ciudadanas*.pdf"), None)
    if cc:
        extra = extraer_numeradas(cc, "competencias_ciudadanas", "cc")
        print(f"Competencias Ciudadanas: {len(extra)} preguntas extraídas de {cc.name}")
        preguntas += extra

    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(preguntas, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Total: {len(preguntas)} -> {salida}")


if __name__ == "__main__":
    main()
