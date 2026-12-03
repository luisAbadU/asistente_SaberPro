"""Configuración centralizada.

Todos los parámetros se leen del archivo .env (o de variables de entorno) y
pueden sobrescribirse en tiempo de ejecución, por ejemplo desde la interfaz.
Así, cambiar de modelo o de servidor (portátil -> Proxmox) no requiere tocar código.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from pathlib import Path

from dotenv import load_dotenv

# Carpeta raíz del proyecto (donde está este paquete)
PROJECT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_DIR / ".env")


def _path(var: str, default: Path) -> Path:
    value = os.getenv(var)
    if not value:
        return default
    p = Path(value)
    return p if p.is_absolute() else (PROJECT_DIR / p).resolve()


@dataclass
class Settings:
    # Servidor de modelos
    ollama_host: str = field(default_factory=lambda: os.getenv("OLLAMA_HOST", "http://localhost:11434"))
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", "qwen3.5:4b"))
    embed_model: str = field(default_factory=lambda: os.getenv("EMBED_MODEL", "bge-m3"))
    # "cpu" deja la GPU libre para el LLM (necesario con GPU de 4 GB); "gpu" para equipos con más VRAM
    embed_device: str = field(default_factory=lambda: os.getenv("EMBED_DEVICE", "cpu").lower())

    # Generación
    temperature: float = field(default_factory=lambda: float(os.getenv("TEMPERATURE", "0.7")))
    num_ctx: int = field(default_factory=lambda: int(os.getenv("NUM_CTX", "4096")))

    # RAG
    top_k: int = field(default_factory=lambda: int(os.getenv("TOP_K", "4")))
    chunk_size: int = field(default_factory=lambda: int(os.getenv("CHUNK_SIZE", "1000")))
    chunk_overlap: int = field(default_factory=lambda: int(os.getenv("CHUNK_OVERLAP", "150")))

    # Rutas
    corpus_dir: Path = field(default_factory=lambda: _path("CORPUS_DIR", PROJECT_DIR.parent / "corpus"))
    db_dir: Path = field(default_factory=lambda: _path("DB_DIR", PROJECT_DIR / "data" / "chroma"))
    collection: str = field(default_factory=lambda: os.getenv("COLLECTION", "saberpro"))

    def with_overrides(self, **kwargs) -> "Settings":
        """Devuelve una copia con algunos parámetros cambiados."""
        return replace(self, **{k: v for k, v in kwargs.items() if v is not None})


def get_settings(**overrides) -> Settings:
    return Settings().with_overrides(**overrides)
