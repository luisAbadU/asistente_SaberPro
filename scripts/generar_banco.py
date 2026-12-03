"""Llena el banco de preguntas validadas (ideal para dejarlo corriendo, p. ej. de noche).

Rota las competencias de cada módulo (para que todas queden representadas) y alterna dificultades.
Cada intento se registra en data/registro_banco.csv para el caso de estudio.

Uso:
  python -m scripts.generar_banco --por-modulo 5
  python -m scripts.generar_banco --modulos lectura_critica razonamiento_cuantitativo --por-modulo 10
"""
import argparse
import csv
import time
from datetime import datetime

from saberpro.asistente import Asistente
from saberpro.catalogo import DIFICULTADES, MODULOS, modulos_con_preguntas


def main() -> None:
    claves = [m.clave for m in modulos_con_preguntas()]
    p = argparse.ArgumentParser()
    p.add_argument("--modulos", nargs="+", default=claves, choices=claves)
    p.add_argument("--por-modulo", type=int, default=5)
    p.add_argument("--dificultad", choices=DIFICULTADES, help="por defecto se alternan baja/media/alta")
    p.add_argument("--azar", action="store_true", help="elegir la competencia al azar según el peso oficial")
    args = p.parse_args()

    a = Asistente()
    registro = a.settings.db_dir.parent / "registro_banco.csv"
    nuevo = not registro.exists()
    f_reg = open(registro, "a", newline="", encoding="utf-8")
    escritor = csv.writer(f_reg)
    if nuevo:
        escritor.writerow(["fecha", "modelo", "modulo", "competencia", "dificultad", "aprobada", "intentos",
                           "segundos", "tokens", "pregunta_id", "advertencias", "motivos_rechazo"])

    t0, aprobadas, fallidas = time.time(), 0, 0
    for modulo in args.modulos:
        print(f"\n=== {MODULOS[modulo].nombre} ===")
        competencias = [c.nombre for c in MODULOS[modulo].competencias]
        for i in range(args.por_modulo):
            n = len(competencias)
            # rotación: la competencia cambia en cada pregunta y la dificultad se desfasa en cada vuelta,
            # así cada competencia termina con preguntas de las tres dificultades
            competencia = None if args.azar else competencias[i % n]
            dificultad = args.dificultad or DIFICULTADES[(i + i // n) % 3]
            t = time.time()
            r = a.generar_pregunta(modulo, competencia=competencia, dificultad=dificultad)
            if r.aprobada:
                a.banco.agregar(r.pregunta)
                aprobadas += 1
                estado = "aprobada"
            else:
                fallidas += 1
                estado = "descartada"
            segundos = time.time() - t
            comp_txt = r.pregunta.competencia if r.pregunta else (competencia or "")
            print(f"  [{i + 1}/{args.por_modulo}] {estado:<10} {dificultad:<5} {len(r.intentos)} intento(s) "
                  f"{segundos:5.0f} s | {comp_txt[:60]}")
            rechazos = [p for it in r.intentos if it.validacion for p in it.validacion.problemas]
            rechazos += [it.error for it in r.intentos if it.error]
            avisos = next((it.validacion.advertencias for it in r.intentos
                           if it.pregunta is r.pregunta and it.validacion), []) if r.pregunta else []
            escritor.writerow([datetime.now().isoformat(timespec="seconds"), a.settings.llm_model, modulo, comp_txt,
                               dificultad, r.aprobada, len(r.intentos), round(segundos, 1),
                               sum(p.tokens for p in r.traza.pasos), r.pregunta.id if r.pregunta else "",
                               " | ".join(avisos), " | ".join(x[:200] for x in rechazos)])
            f_reg.flush()

    f_reg.close()
    total = time.time() - t0
    print(f"\nAprobadas: {aprobadas} | Descartadas: {fallidas} | Tiempo: {total / 60:.1f} min")
    print(f"Banco actual: {len(a.banco)} preguntas -> {dict(a.banco.conteo())}")
    print(f"Registro de esta corrida: {registro}")


if __name__ == "__main__":
    main()
