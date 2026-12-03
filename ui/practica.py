"""Página Práctica: genera una pregunta validada, la califica y muestra el flujo de agentes."""
from __future__ import annotations

import random
import time

import streamlit as st

from saberpro.catalogo import DIFICULTADES, MODULOS, modulos_con_preguntas
from saberpro.schemas import Pregunta

from . import componentes as comp
from .base import ERROR_OLLAMA, Contexto, encabezado, md, nombre_modulo

SEGUN_PESO = "Según el peso oficial"


def render(ctx: Contexto) -> None:
    ss, asis = st.session_state, ctx.asis
    encabezado("Práctica", "Genera preguntas tipo Saber Pro ancladas a los documentos oficiales del Icfes. "
                           "Cada pregunta pasa por el agente Validador antes de mostrarse.")

    with st.container(border=True):
        c1, c2, c3 = st.columns([1.1, 2, 1.1])
        claves = [m.clave for m in modulos_con_preguntas()]
        modulo = c1.selectbox("Módulo", claves, format_func=nombre_modulo, key="pr_mod")
        competencia = c2.selectbox("Competencia", [SEGUN_PESO] + [c.nombre for c in MODULOS[modulo].competencias],
                                   key="pr_comp")
        dificultad = c3.segmented_control("Dificultad", DIFICULTADES, default="media", key="pr_dif") or "media"
        c4, c5, c6 = st.columns([2.2, 1, 1], vertical_alignment="bottom")
        tema = c4.text_input("Tema del contexto (opcional)", placeholder="Medio ambiente, tecnología, salud pública")
        en_banco = [p for p in asis.banco.preguntas if p.modulo == modulo]
        generar = c5.button("Generar pregunta", type="primary", icon=":material/auto_awesome:", width="stretch")
        del_banco = c6.button(f"Tomar del banco ({len(en_banco)})", icon=":material/inventory_2:",
                              disabled=not en_banco, width="stretch")
        with st.expander("Opciones avanzadas"):
            validar = st.toggle("Validar con el agente Validador antes de mostrar", value=True)
            max_intentos = st.slider("Intentos máximos", 1, 5, 3)

    if generar:
        with st.status("Los agentes están trabajando...", expanded=True) as estado:
            try:
                r = asis.generar_pregunta(modulo, None if competencia == SEGUN_PESO else competencia, dificultad,
                                          tema or None, max_intentos, validar, al_evento=estado.write)
                if r.aprobada:
                    estado.update(label=f"Pregunta lista en {r.traza.total_segundos} s", state="complete",
                                  expanded=False)
                else:
                    estado.update(label="No se logró una pregunta válida. Intenta de nuevo.", state="error")
                    if r.intentos and all(it.error for it in r.intentos):
                        st.error(ERROR_OLLAMA + r.intentos[-1].error)
                ss.pr = {"pregunta": r.pregunta, "resultado": r, "fb": None, "inicio": time.time(),
                         "ronda": int(time.time() * 1000)}
            except Exception as e:  # noqa: BLE001
                estado.update(label="Error", state="error")
                st.error(ERROR_OLLAMA + str(e))
    if del_banco:
        ss.pr = {"pregunta": random.choice(en_banco), "resultado": None, "fb": None, "inicio": time.time(),
                 "ronda": int(time.time() * 1000)}

    pr = ss.get("pr")
    if not pr:
        return
    r = pr["resultado"]
    izquierda, derecha = st.columns([2.3, 1], gap="large")

    with izquierda:
        p: Pregunta | None = pr["pregunta"]
        if p is None:
            st.info("Los agentes no lograron una pregunta válida. Revisa los intentos en la columna derecha.")
        else:
            with st.container(border=True):
                comp.chips(p)
                fb = pr["fb"]
                letra = comp.pregunta(p, f"pr{pr['ronda']}", seleccion=fb.respuesta_estudiante if fb else None,
                                      deshabilitada=fb is not None, correcta=p.respuesta_correcta if fb else None)
                if fb is None:
                    if st.button("Responder", type="primary", disabled=letra is None):
                        with st.spinner("Revisando tu respuesta..."):
                            try:
                                pr["fb"] = asis.retroalimentar(p, letra)
                                ctx.historial.registrar(p, letra, "práctica", round(time.time() - pr["inicio"], 1))
                            except Exception as e:  # noqa: BLE001
                                st.error(ERROR_OLLAMA + str(e))
                        st.rerun()
                else:
                    if fb.correcta:
                        st.success("**Respuesta correcta.** " + md(fb.mensaje), icon=":material/check_circle:")
                    else:
                        st.error(f"**Respuesta incorrecta.** Elegiste {fb.respuesta_estudiante}; la correcta es "
                                 f"{fb.respuesta_correcta}. " + md(fb.mensaje), icon=":material/cancel:")
                        if fb.consejo:
                            st.warning("**Consejo.** " + md(fb.consejo), icon=":material/lightbulb:")
                    with st.expander("Explicación completa"):
                        st.markdown(md(p.explicacion))
                    if p.fuentes:
                        st.caption("Fuentes: " + "; ".join(p.fuentes))
                    ya_en_banco = any(q.id == p.id for q in asis.banco.preguntas)
                    if r and r.aprobada and not ya_en_banco:
                        if st.button("Guardar en el banco para simulacros", icon=":material/bookmark_add:"):
                            asis.banco.agregar(p)
                            st.toast("Guardada en el banco")
                            st.rerun()

    with derecha:
        with st.container(border=True):
            if r is None:
                st.markdown("##### Pregunta del banco")
                st.caption("Ya fue validada al generarse, por eso aparece de inmediato.")
            else:
                n_fuentes = len(r.pregunta.fuentes) if r.pregunta else 0
                comp.flujo_agentes(r.traza, r.intentos, n_fuentes)
                # El veredicto y el cálculo revelan la clave: solo se muestran después de responder
                respondida = pr["fb"] is not None or r.pregunta is None
                if not respondida:
                    st.caption("El veredicto del Validador y el cálculo se muestran cuando respondas.")
                else:
                    v = next((it.validacion for it in r.intentos if it.pregunta is r.pregunta and it.validacion), None)
                    if v:
                        comp.veredicto(v.razonamiento)
                    if r.pregunta and r.pregunta.calculo:
                        c = r.pregunta.calculo
                        st.markdown("##### Cálculo")
                        st.code(f"{c['formula_correcta']}\n{c['variables']}", language="text")
