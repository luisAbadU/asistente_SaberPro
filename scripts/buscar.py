"""Prueba la recuperación del RAG desde la terminal.

Uso:
  python -m scripts.buscar "¿cuántas preguntas tiene lectura crítica?"
  python -m scripts.buscar "tipos de textos discontinuos" --modulo lectura_critica -k 3
"""
import argparse
import textwrap

from saberpro.config import get_settings
from saberpro.rag.store import VectorStore


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("consulta")
    p.add_argument("-k", type=int, help="número de fragmentos (top-k)")
    p.add_argument("--modulo", help="filtrar por módulo, p. ej. lectura_critica")
    args = p.parse_args()

    store = VectorStore(get_settings())
    print(f"Fragmentos en la base: {store.count()}")
    if store.count() == 0:
        print("La base vectorial está vacía. Primero ejecuta:  python -m scripts.indexar_corpus")
        return
    results = store.search(args.consulta, k=args.k, module=args.modulo)
    if not results:
        print("Sin resultados (revisa el filtro --modulo).")
    for i, r in enumerate(results, 1):
        print(f"\n[{i}] similitud={r.score:.3f} | {r.metadata['module']} | {r.citation}")
        print(textwrap.indent(textwrap.shorten(r.text, 500, placeholder=" ..."), "    "))


if __name__ == "__main__":
    main()
