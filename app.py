"""Interfaz web del Asistente Saber Pro.

Ejecutar:  streamlit run app.py
El tema visual (paleta y fuentes) está en .streamlit/config.toml; las páginas, en ui/.
"""
import streamlit as st

from ui import documentos, orientacion, practica, progreso, revision, simulacro
from ui.base import PAGINAS, preparar

st.set_page_config(page_title="Asistente Saber Pro", page_icon=":material/school:", layout="wide")

_ctx = {}


def _pagina(modulo):
    def render():
        modulo.render(_ctx["ctx"])
    render.__name__ = modulo.__name__.split(".")[-1]
    return render


PAGINAS.update({
    "orientacion": st.Page(_pagina(orientacion), title="Orientación", icon=":material/forum:", url_path="orientacion"),
    "practica": st.Page(_pagina(practica), title="Práctica", icon=":material/edit_note:", url_path="practica",
                        default=True),
    "simulacro": st.Page(_pagina(simulacro), title="Simulacro", icon=":material/timer:", url_path="simulacro"),
    "progreso": st.Page(_pagina(progreso), title="Mi progreso", icon=":material/insights:", url_path="progreso"),
    "documentos": st.Page(_pagina(documentos), title="Documentos", icon=":material/library_books:",
                          url_path="documentos"),
    "revision": st.Page(_pagina(revision), title="Revisión", icon=":material/fact_check:", url_path="revision"),
})

navegacion = st.navigation(list(PAGINAS.values()), position="hidden")
_ctx["ctx"] = preparar(list(PAGINAS.values()))
navegacion.run()
