"""Prueba los agentes desde la terminal.

Uso:
  python -m scripts.probar_agentes generar --modulo lectura_critica
  python -m scripts.probar_agentes generar --modulo razonamiento_cuantitativo --dificultad alta --guardar
  python -m scripts.probar_agentes orientar "¿cuánto dura el examen y cuántas preguntas tiene?"
"""
import argparse
import textwrap

from saberpro.asistente import Asistente
from saberpro.catalogo import DIFICULTADES, MODULOS
from saberpro.llm import Traza


def imprimir_traza(traza: Traza) -> None:
    print("\nTraza del flujo:")
    for p in traza.pasos:
        extra = f"  ({p.detalle})" if p.detalle else ""
        print(f"  - {p.agente:<11} {p.accion:<35} {p.segundos:6.1f} s  {p.tokens:5d} tokens{extra}")
    print(f"  Total: {traza.total_segundos} s")


def cmd_generar(a: Asistente, args) -> None:
    r = a.generar_pregunta(args.modulo, dificultad=args.dificultad, tema=args.tema,
                           max_intentos=args.intentos, estricto=args.estricto, al_evento=lambda m: print(f"> {m}"))
    p = r.pregunta or (r.intentos[-1].pregunta if r.intentos else None)
    if p:
        print(f"\n{'APROBADA' if r.aprobada else 'NO APROBADA (último intento)'} | {p.modulo} | {p.competencia}\n")
        print(textwrap.fill(p.contexto, 100))
        print(f"\n{p.enunciado}")
        for letra, texto in p.opciones.model_dump().items():
            print(f"  {letra}. {texto}")
        print(f"\nRespuesta correcta: {p.respuesta_correcta}")
        print(textwrap.fill(f"Explicación: {p.explicacion}", 100))
        print(f"Fuentes: {'; '.join(p.fuentes)}")
        if p.calculo:
            print(f"Fórmula correcta: {p.calculo['formula_correcta']}  con {p.calculo['variables']}")
        v = next((i.validacion for i in r.intentos if i.pregunta is p), None)
        if v and v.advertencias:
            print(f"Advertencias: {'; '.join(v.advertencias)}")
        if v and v.razonamiento:
            print(textwrap.fill(f"\nValidador (respondió {v.respuesta_modelo}): {v.razonamiento}", 100))
    if r.aprobada and args.guardar:
        a.banco.agregar(r.pregunta)
        print(f"\nGuardada en el banco ({len(a.banco)} preguntas).")
    imprimir_traza(r.traza)


def cmd_orientar(a: Asistente, args) -> None:
    traza = Traza()
    resp = a.orientador(traza).responder(args.pregunta)
    print(resp.texto)
    print("\nFuentes:")
    for i, f in enumerate(resp.fuentes, 1):
        print(f"  [{i}] {f}")
    imprimir_traza(traza)


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generar")
    g.add_argument("--modulo", default="lectura_critica", choices=[k for k, m in MODULOS.items() if m.genera_preguntas])
    g.add_argument("--dificultad", default="media", choices=DIFICULTADES)
    g.add_argument("--tema")
    g.add_argument("--intentos", type=int, default=3)
    g.add_argument("--guardar", action="store_true", help="guardar en el banco si se aprueba")
    g.add_argument("--estricto", action="store_true", help="rechazar también preguntas posiblemente ambiguas")
    o = sub.add_parser("orientar")
    o.add_argument("pregunta")
    args = parser.parse_args()

    a = Asistente()
    {"generar": cmd_generar, "orientar": cmd_orientar}[args.cmd](a, args)


if __name__ == "__main__":
    main()
