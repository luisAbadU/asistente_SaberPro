"""Página Revisión: evaluación humana de las preguntas del banco (caso de estudio)."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from saberpro.revision import ESCALA_CALIDAD, Revision

from . import componentes as comp
from .base import LETRAS, Contexto, encabezado, md, nombre_modulo

OPC_CLAVE = ["sí", "no", "dudosa"]
OPC_PERT = ["sí", "no"]


def render(ctx: Contexto) -> None:
    ss, asis = st.session_state, ctx.asis
    encabezado("Revisión del banco", "Evaluación humana de las preguntas generadas: ¿la clave es correcta?, "
                                     "¿evalúa la competencia?, ¿qué tan buena es? Estos datos van al informe.")
    revision = Revision(ctx.settings.db_dir.parent / "revision_banco.json")
    banco = asis.banco.preguntas
    if not banco:
        st.info("El banco está vacío.", icon=":material/info:")
        return

    resumen = revision.resumen(banco)
    t = resumen["total"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Revisadas", f"{t['revisadas']} / {t['en_banco']}")
    m2.metric("Clave correcta", f"{t['pct_clave_correcta']:.0%}" if t["pct_clave_correcta"] is not None else "-")
    m3.metric("Evalúa la competencia", f"{t['pct_pertinente']:.0%}" if t["pct_pertinente"] is not None else "-")
    m4.metric("Calidad promedio", f"{t['calidad_promedio']:.1f} / 5" if t["calidad_promedio"] is not None else "-")

    c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
    modulos = sorted({p.modulo for p in banco})
    filtro = c1.multiselect("Módulos", modulos, default=modulos, format_func=nombre_modulo, key="rev_mods")
    solo_pend = c2.toggle("Solo pendientes", value=True, key="rev_pend")
    lista = [p for p in banco if p.modulo in filtro and (not solo_pend or revision.get(p.id) is None)]
    if not lista:
        st.success("No hay preguntas pendientes con este filtro.", icon=":material/task_alt:")
    else:
        ss.setdefault("rev_i", 0)
        ss.rev_i = min(ss.rev_i, len(lista) - 1)
        p = lista[ss.rev_i]
        previa = revision.get(p.id) or {}

        izquierda, derecha = st.columns([2.2, 1], gap="large")
        with izquierda, st.container(border=True):
            st.caption(f"Pregunta {ss.rev_i + 1} de {len(lista)} · id {p.id}")
            comp.chips(p)
            with st.container(border=True, key=f"ctx_rev_{p.id}"):
                st.markdown(md(p.contexto))
            st.markdown(f"#### {md(p.enunciado)}")
            for letra, texto in p.opciones.model_dump().items():
                if letra == p.respuesta_correcta:
                    st.markdown(f":green-background[**{letra}. {md(texto)}**] ← clave marcada")
                else:
                    st.markdown(f"{letra}. {md(texto)}")
            with st.expander("Explicación del generador", expanded=True):
                st.markdown(md(p.explicacion))
            if p.calculo:
                st.code(f"{p.calculo['formula_correcta']}\n{p.calculo['variables']}", language="text")

        with derecha, st.container(border=True):
            st.markdown("##### Tu evaluación")
            with st.form(f"rev_form_{p.id}", border=False):
                clave = st.radio("¿La clave marcada es correcta?", OPC_CLAVE, horizontal=True,
                                 index=OPC_CLAVE.index(previa["clave"]) if previa else None)
                pert = st.radio("¿Evalúa la competencia indicada?", OPC_PERT, horizontal=True,
                                index=OPC_PERT.index(previa["pertinente"]) if previa else None)
                calidad = st.select_slider("Calidad", options=list(ESCALA_CALIDAD), value=previa.get("calidad", 3),
                                           format_func=lambda v: f"{v} – {ESCALA_CALIDAD[v].split(':')[0]}")
                comentario = st.text_area("Comentario (opcional)", previa.get("comentario", ""), height=80,
                                          placeholder="Qué está mal o qué mejorarías")
                enviado = st.form_submit_button("Guardar y seguir", type="primary", width="stretch")
            if enviado:
                if clave is None or pert is None:
                    st.warning("Responde las dos preguntas antes de guardar.")
                else:
                    revision.guardar(p.id, clave, pert, calidad, comentario)
                    if not solo_pend:
                        ss.rev_i += 1
                    st.rerun()
            a, b = st.columns(2)
            if a.button("Anterior", disabled=ss.rev_i == 0, width="stretch"):
                ss.rev_i -= 1
                st.rerun()
            if b.button("Saltar", disabled=ss.rev_i >= len(lista) - 1, width="stretch"):
                ss.rev_i += 1
                st.rerun()
            if previa.get("clave") == "no":
                if st.button("Quitar del banco", icon=":material/delete:", width="stretch",
                             help="La revisión se conserva para el informe"):
                    asis.banco.eliminar(p.id)
                    st.rerun()
            with st.expander("Escala de calidad"):
                for v, txt in ESCALA_CALIDAD.items():
                    st.caption(f"**{v}** · {txt}")

    with st.container(border=True):
        st.markdown("##### Resultados por módulo")
        filas = [{"Módulo": "Total" if m == "total" else nombre_modulo(m), "Revisadas": r["revisadas"],
                  "Clave correcta": r["clave_correcta"], "Clave incorrecta": r["clave_incorrecta"],
                  "Dudosa": r["clave_dudosa"],
                  "% clave correcta": None if r["pct_clave_correcta"] is None else r["pct_clave_correcta"] * 100,
                  "% evalúa la competencia": None if r["pct_pertinente"] is None else r["pct_pertinente"] * 100,
                  "Calidad (1-5)": r["calidad_promedio"]}
                 for m, r in sorted(resumen.items(), key=lambda kv: kv[0] == "total")]
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch",
                     column_config={"% clave correcta": st.column_config.NumberColumn(format="%.0f %%"),
                                    "% evalúa la competencia": st.column_config.NumberColumn(format="%.0f %%")})
        st.download_button("Descargar resultados (JSON)", json.dumps(resumen, ensure_ascii=False, indent=2),
                           file_name="revision_resumen.json", mime="application/json", icon=":material/download:")
