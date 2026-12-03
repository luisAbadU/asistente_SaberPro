"""Página Simulacro: examen cronometrado, una pregunta a la vez, y su resultado por competencia."""
from __future__ import annotations

import math
import time

import pandas as pd
import streamlit as st

from saberpro.catalogo import DIFICULTADES, MINUTOS_POR_PREGUNTA, modulos_con_preguntas

from . import componentes as comp
from .base import ERROR_OLLAMA, Contexto, barra_html, encabezado, md, nombre_modulo


def _calificar(ctx: Contexto, sim: dict) -> None:
    sim["duracion"] = round(time.time() - sim["inicio"])
    for p, r in zip(sim["preguntas"], sim["respuestas"]):
        ctx.historial.registrar(p, r or "-", "simulacro")
    sim["terminado"] = True


def _guardar_respuesta(sim: dict, i: int, clave: str) -> None:
    sim["respuestas"][i] = st.session_state.get(clave)


def _configurar(ctx: Contexto) -> None:
    ss, asis = st.session_state, ctx.asis
    encabezado("Simulacro", "Examen cronometrado con preguntas del banco ya validadas: no espera al modelo.")
    conteo = asis.banco.conteo()
    if not conteo:
        st.info("El banco está vacío. Genera preguntas abajo o con `python -m scripts.generar_banco`.",
                icon=":material/info:")
    else:
        with st.container(border=True):
            mods = st.multiselect("Módulos", list(conteo), default=list(conteo),
                                  format_func=lambda k: f"{nombre_modulo(k)} ({conteo[k]})")
            disponibles = sum(conteo[m] for m in mods)
            if disponibles:
                c1, c2 = st.columns(2)
                n = (c1.slider("Número de preguntas", 1, disponibles, min(10, disponibles))
                     if disponibles > 1 else 1)
                minutos = c2.number_input("Minutos", 1, 300, max(1, math.ceil(n * MINUTOS_POR_PREGUNTA)),
                                          help=f"En el examen real hay unos {MINUTOS_POR_PREGUNTA} min por pregunta")
                if st.button("Iniciar simulacro", type="primary", icon=":material/play_arrow:"):
                    preguntas = asis.banco.muestra(n, mods)
                    ss.sim = {"id": int(time.time()), "preguntas": preguntas, "respuestas": [None] * len(preguntas),
                              "actual": 0, "inicio": time.time(), "limite": minutos * 60, "terminado": False}
                    st.rerun()

    with st.expander("Generar preguntas para el banco", icon=":material/factory:"):
        st.caption("Cada pregunta validada tarda entre 1 y 3 minutos. Para muchas, usa "
                   "`python -m scripts.generar_banco --por-modulo 5` y déjalo corriendo.")
        g_mods = st.multiselect("Módulos a generar", [m.clave for m in modulos_con_preguntas()],
                                format_func=nombre_modulo, key="g_mods")
        g_n = st.number_input("Preguntas por módulo", 1, 20, 2, key="g_n")
        if st.button("Generar", disabled=not g_mods):
            total, hechas = len(g_mods) * g_n, 0
            barra = st.progress(0.0, text="Iniciando...")
            for m in g_mods:
                for i in range(g_n):
                    barra.progress(hechas / total, text=f"{nombre_modulo(m)}: pregunta {i + 1} de {g_n}")
                    try:
                        r = asis.generar_pregunta(m, dificultad=DIFICULTADES[i % 3])
                        if r.aprobada:
                            asis.banco.agregar(r.pregunta)
                    except Exception as e:  # noqa: BLE001
                        st.error(ERROR_OLLAMA + str(e))
                        break
                    hechas += 1
            barra.progress(1.0, text="Listo")
            st.rerun()


def _en_curso(ctx: Contexto, sim: dict) -> None:
    preguntas, n = sim["preguntas"], len(sim["preguntas"])
    i = sim["actual"]
    modulos = sorted({nombre_modulo(p.modulo) for p in preguntas})

    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    with c1:
        encabezado("Simulacro", f"{' y '.join(modulos)} · {n} preguntas del banco validado")
    with c2:
        @st.fragment(run_every=1)
        def reloj():
            restante = sim["limite"] - (time.time() - sim["inicio"])
            if restante <= 0 and not sim["terminado"]:
                _calificar(ctx, sim)
                st.rerun(scope="app")
            m, s = divmod(max(0, int(restante)), 60)
            st.metric("Tiempo restante", f"{m:02d}:{s:02d}")
        reloj()

    respondidas = sum(r is not None for r in sim["respuestas"])
    st.progress(respondidas / n, text=f"Respondidas {respondidas} de {n} · {sim['limite'] // 60} min en total")

    izquierda, derecha = st.columns([2.3, 1], gap="large")
    with izquierda, st.container(border=True):
        p = preguntas[i]
        st.markdown(f'**Pregunta {i + 1}** <span class="chip mod">{nombre_modulo(p.modulo)}</span>',
                    unsafe_allow_html=True)
        clave = f"s{sim['id']}_{i}"
        comp.pregunta(p, clave, seleccion=sim["respuestas"][i],
                      on_change=_guardar_respuesta, args=(sim, i, f"radio_{clave}"))
        a, _, b = st.columns([1, 2, 1])
        if a.button("Anterior", disabled=i == 0, width="stretch"):
            sim["actual"] -= 1
            st.rerun()
        if b.button("Siguiente", type="primary", disabled=i == n - 1, width="stretch"):
            sim["actual"] += 1
            st.rerun()

    with derecha, st.container(border=True):
        st.markdown("##### Preguntas")
        estilo = [f".st-key-nav_{i} button{{background:#FBF1DC!important;border:2px solid #C98A12!important;"
                  "color:#3D2B00!important}"]
        st.markdown(f"<style>{''.join(estilo)}</style>", unsafe_allow_html=True)
        for fila in range(0, n, 5):
            cols = st.columns(5, gap="small")
            for j, col in zip(range(fila, min(fila + 5, n)), cols):
                tipo = "primary" if sim["respuestas"][j] is not None else "secondary"
                if col.button(str(j + 1), key=f"nav_{j}", type=tipo, width="stretch"):
                    sim["actual"] = j
                    st.rerun()
        st.caption("Petróleo: respondida · Ámbar: actual · Blanco: sin responder")
        with st.container(key="finalizar"):
            if st.button("Finalizar y calificar", width="stretch", icon=":material/flag:"):
                _calificar(ctx, sim)
                st.rerun()
        st.caption("Al terminar el tiempo, el simulacro se califica con las respuestas marcadas.")


def _resultado(sim: dict) -> None:
    ss = st.session_state
    preguntas, respuestas = sim["preguntas"], sim["respuestas"]
    modulos = sorted({nombre_modulo(p.modulo) for p in preguntas})
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    with c1:
        encabezado("Resultado del simulacro", f"{' y '.join(modulos)} · {len(preguntas)} preguntas")
    if c2.button("Nuevo simulacro", type="primary", icon=":material/replay:", width="stretch"):
        del ss.sim
        st.rerun()

    df = pd.DataFrame([{"Módulo": nombre_modulo(p.modulo), "Competencia": p.competencia,
                        "Correcta": r == p.respuesta_correcta} for p, r in zip(preguntas, respuestas)])
    aciertos = int(df["Correcta"].sum())
    m1, m2, m3 = st.columns(3)
    m1.metric("Puntaje", f"{aciertos} / {len(df)}", f"{aciertos / len(df):.0%} de aciertos", delta_color="off")
    m2.metric("Tiempo usado", f"{sim['duracion'] // 60:02d}:{sim['duracion'] % 60:02d}",
              f"de {sim['limite'] // 60} min", delta_color="off")
    m3.metric("Sin responder", sum(r is None for r in respuestas), "cuentan como incorrectas", delta_color="off")

    with st.container(border=True):
        st.markdown("##### Resultado por competencia")
        grupos = df.groupby(["Módulo", "Competencia"])["Correcta"].agg(["sum", "count"]).reset_index()
        st.markdown("".join(barra_html(f["Módulo"], f["Competencia"], f["sum"] / f["count"],
                                       f"{int(f['sum'])}/{int(f['count'])}") for _, f in grupos.iterrows()),
                    unsafe_allow_html=True)
        peor = grupos.assign(t=grupos["sum"] / grupos["count"]).sort_values("t").iloc[0]
        if peor["sum"] < peor["count"]:
            st.warning(f"**Para reforzar:** {peor['Competencia']} ({peor['Módulo']}).", icon=":material/lightbulb:")

    with st.container(border=True):
        st.markdown("##### Revisión")
        for i, (p, r) in enumerate(zip(preguntas, respuestas), 1):
            if r is None:
                estado, icono = "Sin responder", ":material/remove_circle_outline:"
            elif r == p.respuesta_correcta:
                estado, icono = "Correcta", ":material/check_circle:"
            else:
                estado, icono = "Incorrecta", ":material/cancel:"
            detalle = f"tu respuesta {r}" if r else "sin respuesta"
            with st.expander(f"{estado} · Pregunta {i} · {nombre_modulo(p.modulo)} · {detalle}, correcta "
                             f"{p.respuesta_correcta}", icon=icono):
                st.markdown(md(p.contexto))
                st.markdown(f"**{md(p.enunciado)}**")
                for letra, texto in p.opciones.model_dump().items():
                    marca = "**" if letra == p.respuesta_correcta else ""
                    st.markdown(f"{marca}{letra}. {md(texto)}{marca}")
                st.info(md(p.explicacion), icon=":material/school:")


def render(ctx: Contexto) -> None:
    sim = st.session_state.get("sim")
    if not sim:
        _configurar(ctx)
    elif not sim["terminado"]:
        _en_curso(ctx, sim)
    else:
        _resultado(sim)
