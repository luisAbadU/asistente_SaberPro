"""Indexa todos los documentos del corpus en la base vectorial.

Uso:
  python -m scripts.indexar_corpus             # indexa (o actualiza) todo
  python -m scripts.indexar_corpus --reset     # borra la base y vuelve a indexar
  python -m scripts.indexar_corpus --dry-run   # solo muestra los fragmentos, sin Ollama
"""
import argparse
import time
from collections import Counter

from saberpro.config import get_settings
from saberpro.rag.chunking import chunk_document
from saberpro.rag.loaders import iter_corpus_files, load_file


def dry_run(settings) -> None:
    total, by_module = 0, Counter()
    for path in iter_corpus_files(settings.corpus_dir):
        doc = load_file(path)
        chunks = chunk_document(doc, settings.chunk_size, settings.chunk_overlap)
        total += len(chunks)
        by_module[doc.metadata["module"]] += len(chunks)
        print(f"{len(chunks):4d} frag | {len(doc.pages):3d} pág | {doc.metadata['module']:<26} "
              f"{doc.metadata['doc_type']:<22} {path.name}")
    print(f"\nTotal: {total} fragmentos")
    for module, n in by_module.most_common():
        print(f"  {module:<26} {n}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="borrar la base antes de indexar")
    parser.add_argument("--dry-run", action="store_true", help="solo fragmentar, sin generar embeddings")
    parser.add_argument("--chunk-size", type=int)
    parser.add_argument("--chunk-overlap", type=int)
    args = parser.parse_args()

    settings = get_settings(chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap)
    print(f"Corpus: {settings.corpus_dir}  | chunk_size={settings.chunk_size} overlap={settings.chunk_overlap}\n")

    if args.dry_run:
        dry_run(settings)
        return

    from saberpro.rag.ingest import ingest_corpus
    from saberpro.rag.store import VectorStore

    store = VectorStore(settings)
    if args.reset:
        store.reset()
        print("Base vectorial reiniciada.\n")

    t = time.time()
    total = ingest_corpus(settings.corpus_dir, store)
    print(f"\nListo: {total} fragmentos indexados con '{settings.embed_model}' en {time.time() - t:.0f} s")
    print(f"La base tiene ahora {store.count()} fragmentos.")


if __name__ == "__main__":
    main()
