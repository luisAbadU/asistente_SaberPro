"""Lectura de documentos: PDF, texto plano/markdown y páginas web (enlaces).

Cada documento se convierte en una lista de `Page` (texto + número de página)
y se le asignan metadatos (módulo y tipo de documento) a partir de su nombre
y de la carpeta donde está.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}

# Palabras clave (sin tildes, en minúscula) para detectar el módulo de un documento.
# El orden importa: se usa la primera coincidencia.
MODULE_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("lectura_critica", ("lectura-critica", "lectura_critica", "lectura critica")),
    ("razonamiento_cuantitativo", ("razonamiento",)),
    ("competencias_ciudadanas", ("ciudadanas",)),
    ("comunicacion_escrita", ("comunicacion",)),
    ("ingles", ("ingles", "english")),
    ("diseno_software", ("software",)),
]

MODULE_NAMES = {
    "lectura_critica": "Lectura Crítica",
    "razonamiento_cuantitativo": "Razonamiento Cuantitativo",
    "competencias_ciudadanas": "Competencias Ciudadanas",
    "comunicacion_escrita": "Comunicación Escrita",
    "ingles": "Inglés",
    "diseno_software": "Diseño de Software",
    "general": "General",
}

# Tipo de documento según la carpeta del corpus
FOLDER_TYPES = {
    "genericos": "marco_referencia",
    "especificos": "guia_especifica",
    "ejemplos": "cuadernillo_ejemplos",
}


@dataclass
class Page:
    number: int
    text: str


@dataclass
class Document:
    source: str                     # nombre del archivo o URL
    pages: list[Page]
    metadata: dict = field(default_factory=dict)


# ---------------------------------------------------------------- utilidades

def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def detect_module(name: str) -> str:
    key = strip_accents(name).lower()
    for module, words in MODULE_KEYWORDS:
        if any(w in key for w in words):
            return module
    return "general"


def detect_doc_type(path: Path) -> str:
    name = strip_accents(path.name).lower()
    if "guia-orientacion" in name or "guia_orientacion" in name:
        return "guia_orientacion"
    for part in reversed(path.parts[:-1]):
        if part.lower() in FOLDER_TYPES:
            return FOLDER_TYPES[part.lower()]
    return "documento"


_NOISE_PATTERNS = [
    re.compile(r"^\s*\d{1,3}\s*$"),                                  # números de página
    re.compile(r"^\s*(contenido|presentaci[oó]n|caracter[ií]sticas|especificaciones)\s*$", re.I),
    re.compile(r"^\s*cuadernillo de preguntas\s*$", re.I),
    re.compile(r"www\.icfes\.gov\.co|l[ií]neas de atenci[oó]n|calle 26 n", re.I),
]


# Páginas sin contenido académico (créditos, derechos de autor, índice)
_BOILERPLATE_MARKERS = re.compile(
    r"t[ée]rminos y condiciones de uso|presidente de la rep[úu]blica|isbn de la versi[óo]n|"
    r"todos los derechos de autor reservados|^\s*[íi]ndice\s*$|^\s*contenido\s*$",
    re.I | re.M,
)
_DOT_LEADERS = re.compile(r"(\s?\.){5,}\s*\d*")


def is_boilerplate(text: str) -> bool:
    """True si la página es de créditos/derechos/índice o casi todo son puntos de índice."""
    if _BOILERPLATE_MARKERS.search(text) and len(_DOT_LEADERS.findall(text)) + text.count("Director") > 2:
        return True
    if re.search(r"t[ée]rminos y condiciones de uso", text, re.I):
        return True
    return len(_DOT_LEADERS.findall(text)) >= 5


def clean_text(text: str) -> str:
    """Quita encabezados/pies repetidos, une palabras cortadas y normaliza espacios."""
    text = text.replace("­", "")                  # guion suave
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)      # palabra-\ncortada -> palabracortada
    lines = []
    for line in text.splitlines():
        if any(p.search(line) for p in _NOISE_PATTERNS):
            continue
        lines.append(line.strip())
    text = "\n".join(lines)
    text = _DOT_LEADERS.sub(" ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ------------------------------------------------------------------- lectores

def load_pdf(path: Path) -> list[Page]:
    import pymupdf as fitz

    pages = []
    with fitz.open(path) as pdf:
        for i, page in enumerate(pdf, start=1):
            # "blocks" respeta mejor las columnas de los PDF del ICFES
            blocks = page.get_text("blocks", sort=True)
            text = "\n\n".join(b[4].strip() for b in blocks if b[6] == 0 and b[4].strip())
            if is_boilerplate(text):
                continue
            text = clean_text(text)
            if text:
                pages.append(Page(i, text))
    return pages


def load_text_file(path: Path) -> list[Page]:
    text = clean_text(path.read_text(encoding="utf-8", errors="ignore"))
    return [Page(1, text)] if text else []


def load_file(path: Path) -> Document:
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        pages = load_pdf(path)
    elif ext in {".txt", ".md"}:
        pages = load_text_file(path)
    else:
        raise ValueError(f"Formato no soportado: {ext}")
    return Document(
        source=path.name,
        pages=pages,
        metadata={"module": detect_module(path.name), "doc_type": detect_doc_type(path)},
    )


def load_url(url: str, module: str | None = None) -> Document:
    """Descarga una página web (o un PDF enlazado) y extrae su texto."""
    import requests

    resp = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 (asistente-saberpro)"})
    resp.raise_for_status()
    ctype = resp.headers.get("content-type", "")

    if "pdf" in ctype or url.lower().endswith(".pdf"):
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(resp.content)
        pages = load_pdf(Path(tmp.name))
        Path(tmp.name).unlink(missing_ok=True)
    else:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        text = clean_text(soup.get_text("\n"))
        pages = [Page(1, text)] if text else []

    return Document(
        source=url,
        pages=pages,
        metadata={"module": module or detect_module(url), "doc_type": "enlace"},
    )


def iter_corpus_files(corpus_dir: Path):
    for path in sorted(Path(corpus_dir).rglob("*")):
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            yield path
