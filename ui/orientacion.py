"""Página Orientación: chat con el agente Orientador (RAG con citas)."""
from __future__ import annotations

import streamlit as st

from saberpro.llm import Traza

from .base import ERROR_OLLAMA, Contexto, encabezado, md

SUGERENCIAS = ["¿Cuánto dura el examen?", "¿Qué evalúa Lectura Crítica?",
               "¿Qué son los textos discontinuos?", "Competencias de Razonamiento Cuantitativo"]
AVATAR_USUARIO, AVATAR_ORIENTADOR = ":material/person:", ":material/menu_book:"


def _fuentes(fuentes: list[str]) -> None:
    if fuentes:
        with st.expander(f"Fuentes consultadas ({len(fuentes)})"):
            for i, f in enumerate(fuentes, 1):
                st.markdown(f"{i}. {f}")


def render(ctx: Contexto) -> None:
    ss = st.session_state
    encabezado("Orientación", "Pregunta sobre la estructura, módulos, competencias y tiempos del examen. "
                              "Las respuestas salen solo de los documentos cargados y citan su fuente.")
    ss.setdefault("chat", [])

    sugerida = None
    cols = st.columns(len(SUGERENCIAS))
    for col, s in zip(cols, SUGERENCIAS):
        if col.button(s, width="stretch"):
            sugerida = s

    for m in ss.chat:
        with st.chat_message(m["role"], avatar=AVATAR_USUARIO if m["role"] == "user" else AVATAR_ORIENTADOR):
            st.markdown(md(m["content"]))
            _fuentes(m.get("fuentes", []))

    pregunta = st.chat_input("Escribe tu pregunta sobre Saber Pro") or sugerida
    if pregunta:
        ss.chat.append({"role": "user", "content": pregunta})
        with st.chat_message("user", avatar=AVATAR_USUARIO):
            st.markdown(md(pregunta))
        with st.chat_message("assistant", avatar=AVATAR_ORIENTADOR):
            traza, partes = Traza(), []
            try:
                flujo, fuentes = ctx.asis.orientador(traza).responder_stream(pregunta)

                def escapado():
                    for parte in flujo:
                        partes.append(parte)
                        yield md(parte)

                st.write_stream(escapado())
                _fuentes(fuentes)
                st.caption(f"Orientador · {len(fuentes)} fuentes · {traza.total_segundos} s")
                ss.chat.append({"role": "assistant", "content": "".join(partes), "fuentes": fuentes})
            except Exception as e:  # noqa: BLE001
                st.error(ERROR_OLLAMA + str(e))

    if ss.chat and st.button("Limpiar conversación", icon=":material/delete_sweep:"):
        ss.chat = []
        st.rerun()
