# Asistente Saber Pro con IA (RAG + agentes)

Prototipo de asistente virtual que apoya la preparación de las pruebas **Saber Pro**:
genera preguntas tipo Saber Pro ancladas a los documentos oficiales del ICFES (RAG),
las califica y explica los errores, y arma simulacros cronometrados.
Todo corre **localmente** con modelos abiertos vía [Ollama](https://ollama.com).

Proyecto final – Sistemas Inteligentes Computacionales 2026-2 (Opción 11).
Universidad Nacional de Colombia, Sede Manizales. Autor: Luis Miguel Abad Hernández.

---

## Requisitos

| Componente | Versión / nota |
|---|---|
| Sistema operativo | Windows 10/11 (también Linux/macOS) |
| Python | 3.11 a 3.13 |
| Ollama | última versión |
| GPU (opcional) | NVIDIA con 4 GB+ de VRAM y driver 550+. Sin GPU funciona, pero más lento |
| RAM | 16 GB recomendados |

## Instalación (Windows / PowerShell)

```powershell
# 1. Entrar a la carpeta del proyecto
cd asistente_saberpro

# 2. Crear y activar un entorno virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1
#   Si PowerShell bloquea el script:
#   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Configuración
copy .env.example .env

# 5. Descargar los modelos
ollama pull qwen3.5:4b
ollama pull bge-m3

# 6. Verificar que todo responde
python -m scripts.verificar_entorno
```

## Corpus (documentos del ICFES)

Los documentos van en la carpeta `corpus/` **al lado** de `asistente_saberpro/`
(se puede cambiar con `CORPUS_DIR` en `.env`):

```
proyecto_final/
├── asistente_saberpro/      <- este proyecto
└── corpus/
    ├── genericos/           guía de orientación + marcos de referencia de los 5 módulos genéricos
    ├── especificos/         guías de módulos específicos (p. ej. Diseño de Software)
    └── ejemplos/            cuadernillos de preguntas liberadas con su clave
```

Fuente: Instituto Colombiano para la Evaluación de la Educación (Icfes), www.icfes.gov.co.
Uso exclusivamente académico; los PDF no se incluyen en el repositorio público. En la entrega del
curso (Moodle) la carpeta `corpus/` va incluida junto al proyecto.

### Documentos usados y dónde descargarlos

Los nombres de archivo no importan (el módulo se detecta por palabras clave del nombre), pero cada
PDF debe ir en su carpeta.

| Carpeta | Documento | Descarga |
|---|---|---|
| `genericos/` | Guía de orientación Saber Pro, módulos genéricos 2026-2 | [Guías de orientación Saber Pro](https://www.icfes.gov.co/evaluaciones-icfes/acerca-del-examen-saber-pro/guias-de-orientacion-examen-saber-pro/) |
| `genericos/` | Marco de referencia Lectura Crítica | [PDF](https://www.icfes.gov.co/wp-content/uploads/2024/11/Descargue-AQUI-el-marco-de-referencia-Lectura-Critica-Saber-11.%C2%B0-Saber-TyT-y-Saber-Pro-2021.pdf) |
| `genericos/` | Marco de referencia Razonamiento Cuantitativo | [PDF](https://www.icfes.gov.co/wp-content/uploads/2024/11/Descargue-AQUI-el-marco-de-referencia-Razonamiento-Cuantitativo-Saber-Pro.pdf) |
| `genericos/` | Marco de referencia Competencias Ciudadanas | [PDF](https://www.icfes.gov.co/wp-content/uploads/2024/11/Descargue-AQUI-el-marco-de-referencia-Competencias-Ciudadanas-Saber-Pro-1.pdf) |
| `genericos/` | Marco de referencia Comunicación Escrita | [PDF](https://www.icfes.gov.co/wp-content/uploads/2024/11/Marco-de-referencia-Modulo-Comunicacion-Escrita-Saber-Pro.pdf) |
| `genericos/` | Marco de referencia Inglés | [PDF](https://www.icfes.gov.co/wp-content/uploads/2024/11/Descargue-AQUI-el-marco-de-referencia-Modulo-Ingles.pdf) |
| `especificos/` | Guía de orientación Diseño de Software 2026-2 | [PDF](https://www.icfes.gov.co/wp-content/uploads/2026/05/diseno-de-software-saber-pro-2026-2.pdf) |
| `ejemplos/` | Cuadernillo de preguntas Lectura Crítica (2026) | [Caja de herramientas Saber Pro](https://www.icfes.gov.co/caja-de-herramientas-saber-pro/) |
| `ejemplos/` | Cuadernillo de preguntas Razonamiento Cuantitativo (2018) | [Caja de herramientas Saber Pro](https://www.icfes.gov.co/caja-de-herramientas-saber-pro/) |
| `ejemplos/` | Cuadernillo de preguntas Competencias Ciudadanas (2018) | [Caja de herramientas Saber Pro](https://www.icfes.gov.co/caja-de-herramientas-saber-pro/) |
| `ejemplos/` | Cuadernillo de preguntas Comunicación Escrita (2018) | [Caja de herramientas Saber Pro](https://www.icfes.gov.co/caja-de-herramientas-saber-pro/) |
| `ejemplos/` | Cuadernillo de preguntas Inglés (2024) | [Caja de herramientas Saber Pro](https://www.icfes.gov.co/caja-de-herramientas-saber-pro/) |
| `ejemplos/` | Cuadernillo de preguntas Diseño de Software (2018) | [Caja de herramientas Saber Pro](https://www.icfes.gov.co/caja-de-herramientas-saber-pro/) |

Con los 13 documentos, `python -m scripts.indexar_corpus` debe terminar con 962 fragmentos.
`scripts.extraer_icfes` busca dos cuadernillos por nombre: el de Lectura Crítica debe llamarse
`cuadernillo-lectura-critica…pdf` y el de Competencias Ciudadanas debe contener `competencias_ciudadanas`
(así se llaman al descargarlos del Icfes).

## Uso

### Interfaz web

```powershell
streamlit run app.py
```

Se abre en el navegador (http://localhost:8501) con cinco pestañas:

| Página | Qué hace |
|---|---|
| Orientación | Chat con el agente Orientador: dudas del examen respondidas con los documentos y sus fuentes |
| Práctica | Genera una pregunta por módulo, competencia y dificultad; califica, explica y muestra el flujo de agentes y el veredicto del Validador |
| Simulacro | Examen cronometrado, una pregunta a la vez con mapa de preguntas; resultado por competencia y revisión |
| Mi progreso | Aciertos por módulo y competencia; recomienda qué reforzar y lleva a practicarlo |
| Documentos | Subir PDF o enlaces al RAG, quitar documentos y probar la búsqueda semántica |
| Revisión | Evaluación humana de las preguntas del banco (caso de estudio) |

La barra lateral tiene la navegación, el estado de Ollama y la configuración (servidor, modelo, temperatura,
top-k, contexto y tamaño de fragmento). El tema visual (paleta petróleo/ámbar, fuentes Inter y Space Grotesk)
está en `.streamlit/config.toml`.

### Banco de preguntas (para simulacros)

```powershell
python -m scripts.generar_banco --por-modulo 5     # tarda 1-3 min por pregunta
```

### Línea de comandos

```powershell
# Indexar el corpus en la base vectorial (ChromaDB)
python -m scripts.indexar_corpus            # agrega/actualiza
python -m scripts.indexar_corpus --reset    # borra y vuelve a indexar
python -m scripts.indexar_corpus --dry-run  # solo muestra los fragmentos

# Probar los agentes
python -m scripts.probar_agentes generar --modulo lectura_critica
python -m scripts.probar_agentes generar --modulo razonamiento_cuantitativo --dificultad alta --guardar
python -m scripts.probar_agentes orientar "¿cuánto dura el examen?"

# Probar la búsqueda semántica
python -m scripts.buscar "¿cuántas preguntas tiene el módulo de lectura crítica?"
python -m scripts.buscar "textos discontinuos" --modulo lectura_critica -k 3
```

## Caso de estudio (evaluación del sistema)

```powershell
python -m scripts.extraer_icfes     # 49 preguntas oficiales (Lectura Crítica y Competencias Ciudadanas) con su clave
python -m scripts.evaluar_icfes     # el modelo las resuelve con y sin RAG (~25 min); se puede interrumpir y reanudar
```

La revisión humana de las preguntas del banco se hace en la página **Revisión** de la aplicación
(clave correcta, si evalúa la competencia y calidad de 1 a 5).

Resultados obtenidos (copias en `docs/resultados/`):

| Medida | Resultado |
|---|---|
| Intentos de generación aprobados por el Validador | 33 de 40 (82,5 %) |
| Claves correctas según revisión humana (33 preguntas) | 28 (84,8 %) |
| Preguntas que evalúan la competencia indicada | 20 (60,6 %) |
| Calidad promedio (1–5) | 3,15 |
| Preguntas oficiales resueltas sin RAG / con RAG (49) | 42 (86 %) / 41 (84 %), McNemar p = 1,0 |

El análisis completo está en el informe final del proyecto, entregado por separado.

| Archivo en `docs/resultados/` | Contenido |
|---|---|
| `registro_banco.csv` | Cada intento de generación: módulo, competencia, dificultad, intentos, tiempo, tokens, motivos de rechazo |
| `banco_preguntas.json` | Las 33 preguntas generadas y validadas |
| `revision_banco.json`, `revision_resumen.json` | Revisión humana por pregunta y resumen por módulo |
| `evaluacion_icfes.csv`, `evaluacion_resumen.json` | Respuesta del modelo a cada pregunta oficial, con y sin RAG, y la tabla resumen |

## Parámetros (`.env`)

| Variable | Por defecto | Descripción |
|---|---|---|
| `OLLAMA_HOST` | `http://localhost:11434` | Servidor de modelos (portátil o servidor remoto) |
| `LLM_MODEL` | `qwen3.5:4b` | Modelo de lenguaje |
| `EMBED_MODEL` | `bge-m3` | Modelo de embeddings (multilingüe) |
| `EMBED_DEVICE` | `cpu` | `cpu` deja la GPU libre para el LLM (GPU de 4 GB); `gpu` en equipos con más VRAM |
| `TEMPERATURE` | `0.7` | Creatividad del modelo |
| `NUM_CTX` | `4096` | Tamaño de contexto |
| `TOP_K` | `4` | Fragmentos recuperados por consulta |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `150` | Tamaño y solapamiento de fragmentos (caracteres) |

Si se cambia `EMBED_MODEL`, hay que reindexar con `--reset`.

## Estructura del código

```
asistente_saberpro/
├── saberpro/
│   ├── config.py          parámetros (lee .env)
│   ├── catalogo.py        módulos y competencias oficiales (Icfes 2026-2)
│   ├── schemas.py         esquemas Pydantic (salida estructurada del LLM)
│   ├── llm.py             cliente Ollama + trazas del flujo
│   ├── asistente.py       orquestación Generador -> Validador (reintentos)
│   ├── banco.py           banco de preguntas validadas
│   ├── agents/
│   │   ├── orientador.py  responde dudas del examen con RAG y citas
│   │   ├── generador.py   genera preguntas ancladas al marco + ejemplo oficial
│   │   ├── validador.py   reglas + resolución a ciegas (guardrail)
│   │   └── evaluador.py   califica y explica errores
│   └── rag/
│       ├── loaders.py     lectura de PDF, texto y enlaces web + metadatos
│       ├── chunking.py    fragmentación con solapamiento
│       ├── store.py       embeddings (Ollama) + base vectorial (ChromaDB)
│       └── ingest.py      proceso de indexación
├── app.py                 interfaz web (Streamlit): navegación entre páginas
├── ui/                    una página por archivo + estilos y componentes comunes
├── .streamlit/config.toml tema visual
├── scripts/               utilidades de línea de comandos
└── docs/
    ├── diseno.md          notas de análisis y diseño
    └── resultados/        datos del caso de estudio
```
