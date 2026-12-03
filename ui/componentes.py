"""Componentes visuales reutilizables: pregunta, flujo de agentes y veredicto del validador."""
from __future__ import annotations

import re

import streamlit as st

from saberpro.llm import Traza
from saberpro.schemas import Pregunta

from .base import LETRAS, esc, md, nombre_modulo


def chips(p: Pregunta) -> None:
    origen = ('<span class="chip ia">Generada por IA · verificada</span>' if p.origen == "generada"
              else '<span class="chip">Pregunta oficial del Icfes</span>')
    st.markdown(f'<span class="chip mod">{esc(nombre_modulo(p.modulo))}</span>'
                f'<span class="chip">{esc(p.competencia)}</span>'
                f'<span class="chip">Dificultad {esc(p.dificultad)}</span>{origen}', unsafe_allow_html=True)


def pregunta(p: Pregunta, clave: str, seleccion: str | None = None, deshabilitada: bool = False,
             correcta: str | None = None, on_change=None, args=()) -> str | None:
    """Dibuja contexto, enunciado y opciones. Si `correcta` se indica, colorea el resultado."""
    with st.container(border=True, key=f"ctx_{clave}"):
        st.markdown(md(p.contexto))
    st.markdown(f"#### {md(p.enunciado)}")
    if correcta:
        reglas = [f'.st-key-op_{clave} div[role="radiogroup"]>label:nth-of-type({LETRAS.index(correcta) + 1})'
                  '{border:2px solid #1D7A4C;background:#E3F3EA}']
        if seleccion and seleccion != correcta:
            reglas.append(f'.st-key-op_{clave} div[role="radiogroup"]>label:nth-of-type({LETRAS.index(seleccion) + 1})'
                          '{border:2px solid #B42318;background:#FBEAE8}')
        st.markdown(f"<style>{''.join(reglas)}</style>", unsafe_allow_html=True)
    st.markdown(f"<style>.st-key-ctx_{clave}{{background:#F7F9F9}}</style>", unsafe_allow_html=True)
    opciones = p.opciones.model_dump()
    with st.container(key=f"op_{clave}"):
        return st.radio("Opciones de respuesta", LETRAS, key=f"radio_{clave}", disabled=deshabilitada,
                        index=LETRAS.index(seleccion) if seleccion in LETRAS else None,
                        format_func=lambda l: f"**{l}.** {md(opciones[l])}", label_visibility="collapsed",
                        on_change=on_change, args=args)


def flujo_agentes(traza: Traza, intentos: list, fuentes: int = 0) -> None:
    """Línea de tiempo del trabajo de los agentes (columna lateral de Práctica)."""
    st.markdown("##### Flujo de agentes")
    items = [f'<li><span class="n">1</span><div><b>Recuperador RAG</b><small>{fuentes} fragmentos de los documentos '
             f'oficiales</small></div></li>']
    for i, paso in enumerate(traza.pasos, 2):
        extra = f" · {paso.detalle}" if paso.detalle else ""
        items.append(f'<li><span class="n">{i}</span><div><b>{esc(paso.agente)}</b><small>{esc(paso.accion)} · '
                     f'{paso.segundos:.1f} s · {paso.tokens} tokens{esc(extra)}</small></div></li>')
    aprobada = any(it.validacion and it.validacion.aprobada for it in intentos)
    n_ok = next((it.numero for it in intentos if it.validacion and it.validacion.aprobada), len(intentos))
    clase, icono = ("ok", "&#10003;") if aprobada else ("ko", "&#10005;")
    titulo = f"Aprobada en el intento {n_ok}" if aprobada else "Sin pregunta válida"
    items.append(f'<li><span class="n {clase}">{icono}</span><div><b>{titulo}</b>'
                 f'<small>Total {traza.total_segundos:.1f} s</small></div></li>')
    st.markdown(f'<ol class="pasos">{"".join(items)}</ol>', unsafe_allow_html=True)

    rechazos = [it for it in intentos if it.validacion and not it.validacion.aprobada]
    if rechazos:
        with st.expander(f"Intentos rechazados ({len(rechazos)})"):
            for it in rechazos:
                st.markdown(f"**Intento {it.numero}:** " + md("; ".join(it.validacion.problemas)))


_VEREDICTO = re.compile(r"([A-D]): ([✔✘]) (.*)")


def veredicto(razonamiento: str | None) -> None:
    """Muestra el juicio del Validador opción por opción (o su razonamiento si es cuantitativa)."""
    if not razonamiento:
        return
    st.markdown("##### Veredicto del Validador")
    partes = [_VEREDICTO.match(x.strip()) for x in razonamiento.split(" | ")]
    if all(partes) and len(partes) == 4:
        filas = "".join(f'<span class="{"si" if m.group(2) == "✔" else "no"}">{m.group(1)}</span>'
                        f'<span>{esc(m.group(3))}</span>' for m in partes)
        st.markdown(f'<div class="veredicto">{filas}</div>', unsafe_allow_html=True)
    else:
        st.caption(md(razonamiento))
