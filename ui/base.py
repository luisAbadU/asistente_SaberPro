"""Elementos comunes de la interfaz: estilos, barra lateral, configuración y utilidades."""
from __future__ import annotations

import html
from dataclasses import dataclass

import streamlit as st

from saberpro.asistente import Asistente
from saberpro.catalogo import MODULOS
from saberpro.config import Settings, get_settings
from saberpro.historial import Historial
from saberpro.rag.loaders import MODULE_NAMES

LETRAS = ["A", "B", "C", "D"]
ERROR_OLLAMA = "No se pudo completar la operación. ¿Está abierto Ollama? Detalle: "
PAGINAS: dict[str, st.Page] = {}     # se llena en app.py (para navegar entre páginas)

CSS = """
<style>
.block-container{max-width:1180px;padding-top:2.2rem}
h1{font-weight:700!important}
[data-testid="stMetric"]{background:#FFFFFF;border:1px solid #D9E1E4;border-radius:12px;padding:14px 18px}
[data-testid="stSidebar"] [data-testid="stMetric"]{background:rgba(255,255,255,.08);border:0;padding:10px 12px}
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]{border-radius:8px;padding:.45rem .7rem}
div[role="radiogroup"]{gap:10px}
div[role="radiogroup"]>label{border:1px solid #D9E1E4;border-radius:10px;padding:12px 14px;background:#FFFFFF;width:100%;margin:0}
div[role="radiogroup"]>label:has(input:checked){border:2px solid #0E5866;background:#E2EEF0}
.chip{display:inline-block;font-size:12px;padding:4px 10px;border-radius:999px;margin:0 6px 6px 0;background:#F1F4F5;color:#3B4A52}
.chip.mod{background:#E2EEF0;color:#0A4652;font-weight:600}
.chip.ia{background:#FBF1DC;color:#7A5100;font-weight:600}
.pasos{list-style:none;padding:0;margin:0}
.pasos li{display:flex;gap:10px;margin:0 0 12px}
.pasos .n{flex:none;width:26px;height:26px;border-radius:50%;background:#E2EEF0;color:#0A4652;font-size:13px;font-weight:600;display:flex;align-items:center;justify-content:center}
.pasos .ok{background:#E3F3EA;color:#14532F}.pasos .ko{background:#FBEAE8;color:#8F1C13}
.pasos b{display:block;font-size:14px}.pasos small{color:#52626B;font-size:13px}
.veredicto{display:grid;grid-template-columns:22px 1fr;gap:6px 8px;font-size:13px;line-height:1.45;color:#3B4A52}
.veredicto .si{color:#1D7A4C;font-weight:700}.veredicto .no{color:#B42318;font-weight:700}
.fila-barra{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr) 64px;gap:14px;align-items:center;margin-bottom:12px;font-size:14px}
.fila-barra span{color:#52626B}
.barra{height:12px;background:#E8EEF0;border-radius:999px;overflow:hidden}.barra>div{height:100%;background:#0E5866}
.barra>div.baja{background:#C98A12}
.st-key-destacado{background:#0B3D47;border-radius:12px;padding:22px}
.st-key-destacado p,.st-key-destacado h3,.st-key-destacado div{color:#FFFFFF}
.st-key-destacado .etiqueta{color:#F2B33D;font-size:12px;font-weight:600;letter-spacing:.06em}
.st-key-finalizar button,.st-key-destacado button{background:#F2B33D;color:#14232B;border:0;font-weight:600}
.marca{display:flex;align-items:center;gap:12px;margin:4px 0 18px}
.marca .logo{width:40px;height:40px;border-radius:10px;background:#F2B33D;display:flex;align-items:center;justify-content:center}
.marca b{font-family:'Space Grotesk',sans-serif;font-size:18px;display:block}.marca small{color:#B9D3D8}
.estado{display:flex;align-items:center;gap:8px;font-size:13px;color:#DCEBEE;margin:6px 0}
.estado i{width:9px;height:9px;border-radius:50%;display:inline-block}
</style>
"""

LOGO = ('<div class="marca"><div class="logo"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" '
        'stroke="#14232B" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M22 10 12 5 2 10l10 5 10-5Z"></path><path d="M6 12v5c3 2 9 2 12 0v-5"></path></svg></div>'
        '<div><b>Asistente Saber Pro</b><small>RAG + agentes locales</small></div></div>')


@dataclass
class Contexto:
    settings: Settings
    asis: Asistente
    historial: Historial
    ollama_ok: bool


def md(texto: str) -> str:
    """Escapa '$' para que Streamlit no lo interprete como LaTeX (precios en pesos)."""
    return (texto or "").replace("$", r"\$")


def esc(texto: str) -> str:
    return html.escape(texto or "")


def nombre_modulo(clave: str) -> str:
    return MODULOS[clave].nombre if clave in MODULOS else MODULE_NAMES.get(clave, clave)


def encabezado(titulo: str, subtitulo: str) -> None:
    st.title(titulo)
    st.caption(subtitulo)


def barra_html(etiqueta: str, detalle: str, valor: float, texto: str) -> str:
    clase = "baja" if valor < 0.5 else ""
    return (f'<div class="fila-barra"><div><b>{esc(etiqueta)}</b><br><span>{esc(detalle)}</span></div>'
            f'<div class="barra"><div class="{clase}" style="width:{valor * 100:.0f}%"></div></div>'
            f'<div style="text-align:right;font-weight:600">{esc(texto)}</div></div>')


@st.cache_data(ttl=30, show_spinner=False)
def listar_modelos(host: str) -> list[str]:
    try:
        import ollama

        return sorted(m.model for m in ollama.Client(host=host).list().models)
    except Exception:  # noqa: BLE001
        return []


@st.cache_resource(show_spinner="Cargando la base vectorial...")
def obtener_asistente(_settings, clave: tuple) -> Asistente:
    return Asistente(_settings)


def preparar(paginas: list | None = None) -> Contexto:
    """Aplica estilos y dibuja la barra lateral (marca, navegación, estado y configuración)."""
    st.markdown(CSS, unsafe_allow_html=True)
    base = get_settings()
    with st.sidebar:
        st.markdown(LOGO, unsafe_allow_html=True)
        for p in paginas or []:
            st.page_link(p, label=p.title, icon=p.icon)
        st.divider()

        with st.expander("Configuración del modelo", icon=":material/tune:"):
            host = st.text_input("Servidor Ollama", base.ollama_host,
                                 help="Portátil: http://localhost:11434 · Servidor: http://IP:11434")
            modelos = listar_modelos(host)
            opciones = [m for m in modelos if not any(x in m for x in ("embed", "bge"))] or [base.llm_model]
            llm = st.selectbox("Modelo de lenguaje", opciones,
                               index=opciones.index(base.llm_model) if base.llm_model in opciones else 0)
            temp = st.slider("Temperatura", 0.0, 1.5, float(base.temperature), 0.1)
            top_k = st.slider("Fragmentos recuperados (top-k)", 1, 10, int(base.top_k))
            ctx = st.select_slider("Contexto (tokens)", [2048, 4096, 8192], int(base.num_ctx))
            size = st.number_input("Tamaño de fragmento", 300, 3000, int(base.chunk_size), 100,
                                   help="Se aplica a los documentos que indexes desde ahora")
            overlap = st.number_input("Solapamiento", 0, 500, int(base.chunk_overlap), 25)
            st.caption(f"Embeddings: {base.embed_model} en {base.embed_device.upper()}")

        settings = base.with_overrides(ollama_host=host, llm_model=llm, temperature=temp, top_k=top_k,
                                       num_ctx=ctx, chunk_size=int(size), chunk_overlap=int(overlap))
        asis = obtener_asistente(settings, (host, llm, temp, top_k, ctx, int(size), int(overlap)))
        asis.banco.recargar()
        color, texto = ("#5FD39A", f"Ollama conectado · {llm}") if modelos else ("#F28B82", "Ollama no responde")
        st.markdown(f'<div class="estado"><i style="background:{color}"></i>{esc(texto)}</div>',
                    unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        c1.metric("Fragmentos", asis.store.count())
        c2.metric("Banco", len(asis.banco))

    historial = Historial(settings.db_dir.parent / "historial.json")
    return Contexto(settings, asis, historial, bool(modelos))
