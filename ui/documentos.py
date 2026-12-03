"""Página Documentos: base de conocimiento del RAG (subir, quitar y probar la búsqueda)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from saberpro.rag.ingest import ingest_file, ingest_url
from saberpro.rag.loaders import MODULE_NAMES, SUPPORTED_EXTENSIONS

from .base import ERROR_OLLAMA, Contexto, esc, nombre_modulo

TIPOS = {"marco_referencia": "Marco de referencia", "guia_orientacion": "Guía de orientación",
         "guia_especifica": "Guía específica", "cuadernillo_ejemplos": "Cuadernillo de ejemplos",
         "enlace": "Enlace web", "documento": "Documento"}
OPCIONES_MOD = ["auto"] + list(MODULE_NAMES)


def _fmt_mod(k: str) -> str:
    return "Detectar automáticamente" if k == "auto" else MODULE_NAMES[k]


def render(ctx: Contexto) -> None:
    asis, settings = ctx.asis, ctx.settings
    fuentes = asis.store.sources()

    c1, c2, c3 = st.columns([3, 1, 1], vertical_alignment="bottom")
    with c1:
        st.title("Documentos")
        st.caption(f"Base de conocimiento del RAG: guías y marcos de referencia del Icfes, fragmentados e "
                   f"indexados con {settings.embed_model}.")
    c2.metric("Documentos", len(fuentes))
    c3.metric("Fragmentos", asis.store.count())

    izquierda, derecha = st.columns(2, gap="medium")
    with izquierda, st.container(border=True):
        st.markdown("##### Subir archivos")
        archivos = st.file_uploader("Archivos PDF, TXT o MD", accept_multiple_files=True,
                                    type=[e.strip(".") for e in SUPPORTED_EXTENSIONS])
        mod_arch = st.selectbox("Módulo", OPCIONES_MOD, format_func=_fmt_mod, key="mod_arch")
        if st.button("Indexar archivos", type="primary", disabled=not archivos, width="stretch"):
            destino = Path(settings.corpus_dir) / "subidos"
            destino.mkdir(parents=True, exist_ok=True)
            for f in archivos:
                ruta = destino / f.name
                ruta.write_bytes(f.getvalue())
                with st.spinner(f"Indexando {f.name}..."):
                    try:
                        n = ingest_file(ruta, asis.store, None if mod_arch == "auto" else mod_arch)
                        st.success(f"{f.name}: {n} fragmentos", icon=":material/check_circle:")
                    except Exception as e:  # noqa: BLE001
                        st.error(f"{f.name}: {e}")
    with derecha, st.container(border=True):
        st.markdown("##### Agregar enlace")
        url = st.text_input("Página web o PDF", placeholder="https://www.icfes.gov.co/...")
        mod_url = st.selectbox("Módulo", OPCIONES_MOD, format_func=_fmt_mod, key="mod_url")
        if st.button("Descargar e indexar", disabled=not url, width="stretch"):
            with st.spinner("Descargando e indexando..."):
                try:
                    n = ingest_url(url, asis.store, None if mod_url == "auto" else mod_url)
                    st.success(f"{n} fragmentos indexados", icon=":material/check_circle:")
                except Exception as e:  # noqa: BLE001
                    st.error(f"No se pudo indexar el enlace: {e}")

    with st.container(border=True):
        st.markdown("##### Probar la búsqueda semántica")
        b1, b2, b3 = st.columns([3, 1.4, 1])
        q = b1.text_input("Consulta", placeholder="¿Qué son los textos discontinuos?")
        q_mod = b2.selectbox("Módulo", ["todos"] + list(MODULE_NAMES),
                             format_func=lambda k: "Todos" if k == "todos" else MODULE_NAMES[k], key="q_mod")
        q_k = b3.number_input("Resultados", 1, 10, settings.top_k)
        if q:
            try:
                for r in asis.store.search(q, k=int(q_k), module=None if q_mod == "todos" else q_mod):
                    with st.container(border=True):
                        st.markdown(f'<span class="chip mod">{r.score:.3f}</span>'
                                    f'<span class="chip">{esc(r.citation)}</span>', unsafe_allow_html=True)
                        st.write(r.text)
            except Exception as e:  # noqa: BLE001
                st.error(ERROR_OLLAMA + str(e))

    with st.container(border=True):
        st.markdown("##### Documentos indexados")
        if fuentes:
            st.dataframe(pd.DataFrame([{"Documento": k, "Módulo": nombre_modulo(v["module"]),
                                        "Tipo": TIPOS.get(v["doc_type"], v["doc_type"]), "Fragmentos": v["chunks"]}
                                       for k, v in sorted(fuentes.items())]), hide_index=True, width="stretch")
            q1, q2 = st.columns([3, 1], vertical_alignment="bottom")
            quitar = q1.selectbox("Quitar un documento de la base", sorted(fuentes), key="quitar")
            if q2.button("Quitar", icon=":material/delete:", width="stretch",
                         help="No borra el archivo, solo sus fragmentos de la base vectorial"):
                asis.store.delete_source(quitar)
                st.rerun()
        else:
            st.caption("Aún no hay documentos. Sube archivos o ejecuta `python -m scripts.indexar_corpus`.")
