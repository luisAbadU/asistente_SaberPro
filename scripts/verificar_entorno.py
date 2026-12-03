"""Verifica que Ollama responda y que los modelos configurados estén descargados.

Uso:  python -m scripts.verificar_entorno
"""
import sys
import time

from saberpro.config import get_settings


def main() -> int:
    s = get_settings()
    print(f"Servidor Ollama : {s.ollama_host}")
    print(f"Modelo LLM      : {s.llm_model}")
    print(f"Modelo embedding: {s.embed_model}  (en {s.embed_device.upper()})")
    print(f"Corpus          : {s.corpus_dir}  ({'existe' if s.corpus_dir.exists() else 'NO EXISTE'})")
    print(f"Base vectorial  : {s.db_dir}\n")

    import ollama

    client = ollama.Client(host=s.ollama_host)
    try:
        models = {m.model for m in client.list().models}
    except Exception as e:  # noqa: BLE001
        print(f"[ERROR] No se pudo conectar con Ollama: {e}")
        print("        ¿Está abierto Ollama? Prueba:  ollama list")
        return 1

    ok = True
    for name in (s.llm_model, s.embed_model):
        present = name in models or f"{name}:latest" in models
        print(f"[{'OK' if present else 'FALTA'}] {name}" + ("" if present else f"   ->  ollama pull {name}"))
        ok &= present
    if not ok:
        return 1

    from saberpro.rag.store import OllamaEmbedder

    t = time.time()
    vec = OllamaEmbedder(s).embed(["prueba de embeddings"])[0]
    print(f"\nEmbedding OK: dimensión {len(vec)} en {time.time() - t:.1f} s")

    t = time.time()
    resp = client.chat(model=s.llm_model, think=False,
                       messages=[{"role": "user", "content": "Responde solo: listo"}],
                       options={"num_predict": 10})
    print(f"LLM OK: '{resp.message.content.strip()}' en {time.time() - t:.1f} s")
    print("\nRevisa con 'ollama ps': el LLM debe usar GPU y el de embeddings 100% CPU.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
