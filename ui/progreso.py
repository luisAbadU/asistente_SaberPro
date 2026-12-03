"""Página Mi progreso: aciertos por módulo y competencia, con recomendación de qué reforzar."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from saberpro.catalogo import MODULOS

from .base import PAGINAS, Contexto, barra_html, encabezado, esc, nombre_modulo


def render(ctx: Contexto) -> None:
    encabezado("Mi progreso", "Resumen de todas tus respuestas en práctica y simulacros.")
    if not ctx.historial.registros:
        st.info("Aún no hay respuestas registradas. Practica o haz un simulacro.", icon=":material/info:")
        return

    df = pd.DataFrame(ctx.historial.registros)
    df["Módulo"] = df["modulo"].map(nombre_modulo)
    m1, m2, m3 = st.columns(3)
    m1.metric("Preguntas respondidas", len(df))
    m2.metric("Aciertos", f"{df['correcta'].mean():.0%}")
    m3.metric("Simulacros / práctica",
              f"{(df['origen'] == 'simulacro').sum()} / {(df['origen'] == 'práctica').sum()}")

    comp = (df.groupby(["modulo", "Módulo", "competencia"])["correcta"].agg(["mean", "count"])
            .reset_index().sort_values(["mean", "count"], ascending=[True, False]))
    debil = comp.iloc[0]

    izquierda, derecha = st.columns([1.3, 1], gap="medium")
    with izquierda, st.container(border=True):
        st.markdown("##### Aciertos por módulo")
        por_mod = df.groupby("Módulo")["correcta"].agg(["mean", "count"]).reset_index()
        st.markdown("".join(barra_html(f["Módulo"], f"{int(f['count'])} respondidas", f["mean"], f"{f['mean']:.0%}")
                            for _, f in por_mod.iterrows()), unsafe_allow_html=True)
    with derecha, st.container(key="destacado"):
        st.markdown('<div class="etiqueta">RECOMENDACIÓN</div>', unsafe_allow_html=True)
        st.markdown(f"### Refuerza {esc(debil['competencia'])}")
        st.markdown(f"Es tu competencia con menos aciertos ({debil['mean']:.0%}) en {debil['Módulo']}.")
        practica = PAGINAS.get("practica")
        if practica and debil["modulo"] in MODULOS and MODULOS[debil["modulo"]].genera_preguntas:
            if st.button("Practicar esta competencia", icon=":material/arrow_forward:"):
                st.session_state["pr_mod"] = debil["modulo"]
                st.session_state["pr_comp"] = debil["competencia"]
                st.switch_page(practica)

    with st.container(border=True):
        st.markdown("##### Por competencia (de la más débil a la más fuerte)")
        tabla = comp.assign(**{"% aciertos": (comp["mean"] * 100).round(0)})[
            ["Módulo", "competencia", "count", "% aciertos"]].rename(
            columns={"competencia": "Competencia", "count": "Respondidas"})
        st.dataframe(tabla, hide_index=True, width="stretch",
                     column_config={"% aciertos": st.column_config.ProgressColumn(
                         "% aciertos", min_value=0, max_value=100, format="%d %%")})

    if st.button("Borrar historial", icon=":material/delete:"):
        ctx.historial.reiniciar()
        st.rerun()
