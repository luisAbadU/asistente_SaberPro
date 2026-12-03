# Análisis y diseño – Asistente Saber Pro con IA

> Borrador de trabajo. Base para el documento final de análisis y diseño.

## 1. Problema

Los estudiantes que se preparan para Saber Pro enfrentan obstáculos académicos, logísticos y emocionales:

| # | Obstáculo (enunciado del proyecto) | Respuesta del sistema |
|---|---|---|
| 1 | Desconocimiento de la estructura y el enfoque del examen | Agente **Orientador** que responde con base en la guía oficial (RAG) |
| 2 | Poca familiaridad con los módulos genéricos | Agente **Generador** de preguntas por módulo, competencia y dificultad |
| 3 | Manejo deficiente del tiempo | **Simulacro** cronometrado con tiempo por pregunta |
| 4 | Sobrecarga del último semestre | Práctica corta y enfocada (sesiones de 5–10 preguntas) |
| 5 | Falta de simulacros reales | Simulacro con banco de preguntas validadas + preguntas liberadas del ICFES |
| 6 | Nervios y fatiga mental | Retroalimentación inmediata y explicada; reporte de progreso por competencia |

**Usuarios:** estudiantes que han aprobado el 75 % de los créditos de su programa (población que presenta Saber Pro).

## 2. Alcance

- **Módulos genéricos** (todos los estudiantes): Lectura Crítica, Razonamiento Cuantitativo, Competencias Ciudadanas, Comunicación Escrita, Inglés.
- **Caso de estudio medido** en los módulos de selección múltiple en español: Lectura Crítica, Razonamiento Cuantitativo y Competencias Ciudadanas.
- **Módulo específico de demostración:** Diseño de Software (programa Administración de Sistemas). Cualquier otra guía puede cargarse desde la interfaz.
- Fuera de alcance: calificación oficial de Comunicación Escrita, preguntas con gráficas/imágenes complejas, cuentas de usuario.

## 3. Requisitos

**Funcionales**
- RF1. Cargar documentos (PDF, TXT, MD) y enlaces web, e indexarlos en una base vectorial.
- RF2. Responder preguntas sobre el examen citando la fuente (documento y página).
- RF3. Generar preguntas de selección múltiple tipo Saber Pro por módulo, competencia y dificultad.
- RF4. Validar automáticamente cada pregunta generada antes de mostrarla.
- RF5. Calificar la respuesta del estudiante y explicar por qué cada opción es correcta o incorrecta.
- RF6. Simulacro con número de preguntas y tiempo configurables; reporte por competencia.
- RF7. Parametrizar modelo, servidor, temperatura, top-k y tamaño de fragmento sin modificar código.

**No funcionales**
- RNF1. Ejecución local (sin enviar datos a terceros) con hardware modesto (GPU de 4 GB).
- RNF2. Respuestas fundamentadas: toda pregunta/explicación referencia fragmentos recuperados.
- RNF3. Interfaz web sencilla en español.
- RNF4. Instalación reproducible con una guía paso a paso.

## 4. Técnicas de IA y justificación

| Técnica | Por qué | Condiciones de aplicación |
|---|---|---|
| **LLM local** (`qwen3.5:4b` vía Ollama) | Genera lenguaje natural en español, gratis y privado | Sin modo *thinking* (latencia); salida en JSON estructurado; temperatura moderada |
| **RAG** (embeddings `bge-m3` + ChromaDB) | Ancla las preguntas a las competencias y afirmaciones oficiales del ICFES y reduce alucinaciones | Corpus oficial fragmentado (1000 car., solape 150); filtro por módulo; top-k 3–5 |
| **Aprendizaje por pocos ejemplos** (*few-shot*) | Las preguntas liberadas del ICFES muestran el estilo real de los ítems | Se recuperan ejemplos del mismo módulo desde los cuadernillos |
| **Cálculo simbólico** (evaluador seguro de fórmulas) | El LLM falla en aritmética; el código no | En Razonamiento Cuantitativo la clave y los distractores salen de fórmulas evaluadas por Python |
| **Arquitectura multiagente con validación** | Una sola llamada al LLM produce claves erróneas (ver prueba preliminar) | Generador → Validador; se reintenta si la validación falla |

**Evidencia preliminar (30-nov):** con `qwen3.5:4b` sin RAG, una de dos preguntas tenía la clave mal marcada (la opción "correcta" contradecía el texto). Esto motiva el RAG y el agente validador.

## 5. Arquitectura

```mermaid
flowchart LR
    U[Estudiante] --> UI[Interfaz Streamlit]
    UI --> O[Agente Orientador]
    UI --> G[Agente Generador]
    UI --> E[Agente Evaluador/Explicador]
    UI --> S[Simulacro]
    G --> V[Agente Validador]
    V -- rechazada --> G
    V -- aprobada --> B[(Banco de preguntas)]
    S --> B
    O & G & E --> R[Recuperador RAG]
    R --> DB[(ChromaDB)]
    I[Ingesta: PDF / URL] --> C[Fragmentación] --> EM[Embeddings bge-m3] --> DB
    O & G & V & E --> LLM[LLM qwen3.5:4b<br/>Ollama]
```

**Capa de datos (implementada 2-dic):**
- `loaders.py`: lee PDF (PyMuPDF por bloques para respetar columnas), texto y URL; elimina páginas de créditos, índices y pies de página; asigna metadatos `module` y `doc_type`.
- `chunking.py`: fragmenta por párrafos/oraciones con solapamiento y conserva la página para citar.
- `store.py`: embeddings con Ollama y base ChromaDB persistente (similitud coseno), con filtros por módulo y tipo de documento.
- Corpus actual: 13 documentos → **962 fragmentos**.

| Módulo | Fragmentos |
|---|---|
| Lectura Crítica | 228 |
| Competencias Ciudadanas | 213 |
| Razonamiento Cuantitativo | 160 |
| Comunicación Escrita | 124 |
| General (guía de orientación) | 88 |
| Inglés | 84 |
| Diseño de Software | 65 |

## 6. Agentes

| Agente | Entrada | Proceso | Salida |
|---|---|---|---|
| Orientador | Pregunta libre del estudiante | Recupera de guía + marcos; responde solo con el contexto | Respuesta + citas |
| Generador | Módulo, competencia, dificultad | Recupera afirmaciones/evidencias del marco + 1–2 ejemplos del cuadernillo; genera ítem | Pregunta en JSON |
| Validador | Pregunta en JSON (sin la clave). En Razonamiento Cuantitativo: plantea su propia fórmula y se compara numéricamente con la del Generador | Reglas deterministas + juzga **cada opción por separado** como correcta/incorrecta según el contexto. Aprueba solo si hay exactamente una correcta y coincide con la clave; 0 correctas o clave distinta = rechazo; 2+ correctas = advertencia de ambigüedad | Aprobada / rechazada + motivo |
| Evaluador/Explicador | Pregunta + respuesta del estudiante | Compara con la clave; explica la correcta y por qué la elegida falla | Retroalimentación + competencia evaluada |
| Simulacro (módulo) | N preguntas, minutos, módulos | Toma preguntas del banco validado y de las liberadas; cronometra | Puntaje por módulo y competencia |

### Formato de pregunta (JSON)

```json
{
  "modulo": "lectura_critica",
  "competencia": "Reflexiona a partir de un texto y evalúa su contenido",
  "dificultad": "media",
  "contexto": "Texto o situación de 80-200 palabras...",
  "enunciado": "¿Cuál es la intención principal del autor?",
  "opciones": {"A": "...", "B": "...", "C": "...", "D": "..."},
  "respuesta_correcta": "B",
  "explicacion": "La B es correcta porque ... La A falla porque ...",
  "fuentes": ["marco-referencia-lectura-critica.pdf, p. 21"]
}
```

### Hallazgos de las pruebas con el modelo real (2-dic)

| Versión del validador | Problema observado | Ajuste |
|---|---|---|
| Elegir la mejor opción + listar defendibles | JSON cortado por razonamientos largos (Razonamiento Cuantitativo) | Razonamiento ≤80 palabras, reintento con el doble de tokens |
| Igual | Rechazaba todo por "ambigüedad"; detectó un distractor verdadero pero incompleto | Regla en el Generador: los distractores deben ser falsos por una razón concreta |
| Igual | Aprobó una pregunta de Lectura Crítica en la que **ninguna** opción era correcta: el modelo eligió "la menos mala" y su propio razonamiento lo contradecía | Validación **opción por opción** (correcta/incorrecta), que permite detectar "ninguna correcta" |
| — | Pregunta de Razonamiento Cuantitativo con la fórmula en el contexto y opciones que describían procedimientos | Regla: sin fórmulas en el contexto; opciones = resultados numéricos |
| Opción por opción | Razonamiento Cuantitativo: 3 de 3 preguntas rechazadas (claves mal calculadas y una pregunta incoherente que restaba pesos y porcentajes). El validador funcionó; el problema es que un LLM de 4B no hace aritmética confiable | **Generación neuro-simbólica**: el LLM plantea la situación, la fórmula correcta y 3 fórmulas con errores típicos; Python las evalúa de forma segura (AST), formatea las cifras, verifica que los datos estén en el contexto y que las 4 opciones sean distintas, y ubica la clave al azar. El validador solo revisa que la fórmula responda la pregunta |

| Neuro-simbólico + revisión de coherencia | Aprobó una pregunta que pedía el "porcentaje de disminución" (28 %) cuya fórmula calculaba lo que quedaba (72 %): la aritmética era exacta pero la cuenta era otra, y el validador lo aceptó | **Doble planteamiento independiente**: el Validador escribe su propia fórmula sin ver la del Generador; Python evalúa ambas y solo se aprueba si coinciden. La revisión de coherencia queda como respaldo |

| Doble planteamiento | Falso rechazo: el Validador se equivocó en un problema de varios pasos (porcentaje sobre un total con descuento) mientras el Generador tenía razón; además el contexto mostraba nombres de variables y un distractor era un dato del enunciado | Hasta **2 planteamientos** del Validador (el 2.º con temperatura 0,5): se aprueba si alguno coincide. Generador limitado a problemas de 2–3 operaciones; reglas que rechazan distractores iguales a un dato y nombres de variables en el texto. Riesgo aceptado: que el 2.º intento coincida con un error común; se mide en la evaluación |

| Reglas de cálculo | Generación del banco (24 intentos registrados): Razonamiento Cuantitativo aprobó 3/6 y los demás módulos 23/23. Casi todos los descartes de Razonamiento Cuantitativo vinieron de reglas automáticas demasiado estrictas, no del Validador: redondeo que igualaba opciones (6,25 y 6,67 → "6"), datos escritos en palabras ("seis meses") y distractores iguales a un dato | Más decimales automáticamente si el redondeo junta opciones; reconocimiento de números en palabras; se permite un distractor igual a un dato (error típico real) y se compara con el valor sin redondear |

Tiempos observados (GTX 1650): generación 38–99 s, validación 9–25 s; una pregunta aprobada toma entre 1 y 5 minutos según los reintentos → se justifica el banco de preguntas pregeneradas.

## 7. Guardrails

- Validación de esquema (Pydantic): campos obligatorios, exactamente 4 opciones, clave ∈ {A, B, C, D}.
- Validación semántica por el agente Validador; máximo 2 reintentos.
- Respuestas del Orientador restringidas al contexto recuperado ("no está en los documentos" si no hay evidencia).
- Rechazo de solicitudes fuera del tema Saber Pro.
- Todas las salidas incluyen la fuente (documento y página).

## 8. Parametrización

Servidor Ollama, modelo LLM, modelo de embeddings, temperatura, tamaño de contexto, top-k, tamaño y solape de fragmentos, módulo, competencia, dificultad, número de preguntas y tiempo del simulacro.

## 9. Escalabilidad (trabajo futuro)

La lógica (`saberpro.Asistente`) no depende de la interfaz, así que se puede cambiar la capa de presentación sin reescribir los agentes. El cuello de botella real es la inferencia del LLM (1–3 min por pregunta validada en una GPU de 4 GB); por eso el simulacro usa un banco pregenerado.

| Escala | Interfaz | Procesamiento | Modelos / datos |
|---|---|---|---|
| Prototipo (entrega) | Streamlit | En la misma app | Ollama en portátil, ChromaDB local |
| Varios usuarios | Streamlit o web propia | API FastAPI + cola de tareas en segundo plano | Ollama en servidor Proxmox (GPU 6 GB), banco grande |
| Institucional | Web (React) o integración con Moodle | FastAPI con varios workers | Servidor de inferencia (vLLM) con más GPU, pgvector |

## 10. Plan de evaluación (caso de estudio)

1. **Exactitud sobre preguntas reales del ICFES:** el agente Evaluador resuelve las preguntas liberadas (con clave oficial) **con y sin RAG**; se compara el % de aciertos.
2. **Calidad de preguntas generadas:** 30–50 preguntas en 3 módulos; % que pasa el validador, % con clave correcta según revisión humana, puntuación 1–5 de pertinencia.
3. **Desempeño:** tiempo por pregunta y tokens/s (portátil GTX 1650; servidor GTX 1660 Super como fase posterior).
4. **Usabilidad:** prueba con 2–3 estudiantes.
