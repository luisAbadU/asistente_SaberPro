<!--
Informe final – Proyecto Sistemas Inteligentes Computacionales 2026-2 (Opción 11)
Formato: normas APA 7.ª edición (trabajo de estudiante), en Markdown.
-->

# Asistente virtual con inteligencia artificial para la preparación de las pruebas Saber Pro: generación y validación de preguntas con RAG y agentes conversacionales locales

**Luis Miguel Abad Hernández**

Administración de Sistemas Informáticos, Universidad Nacional de Colombia, Sede Manizales

Sistemas Inteligentes Computacionales

Néstor Darío Duque Méndez

8 de diciembre de 2026

---

## Resumen

Quienes presentan el examen Saber Pro suelen llegar sin conocer bien su estructura, con poca práctica en los módulos genéricos y sin simulacros suficientes. Este proyecto construyó un prototipo de asistente virtual que genera preguntas tipo Saber Pro a partir de los documentos oficiales del Instituto Colombiano para la Evaluación de la Educación (Icfes), las verifica antes de mostrarlas, califica las respuestas del estudiante, le explica sus errores y le arma simulacros cronometrados. Todo corre en un portátil: un modelo de lenguaje de 4.000 millones de parámetros (`qwen3.5:4b`, ejecutado con Ollama en una GPU de 4 GB), una base vectorial con 962 fragmentos de 13 documentos del Icfes y cinco agentes con funciones separadas. En Razonamiento Cuantitativo el modelo escribe fórmulas y el código hace las cuentas. De 40 intentos de generación, 33 terminaron en una pregunta aprobada por el agente Validador (82,5 %). En la revisión humana de esas 33 preguntas, 28 tenían la clave correcta (84,8 %), pero solo 20 evaluaban la competencia que decían evaluar (60,6 %). Sobre 49 preguntas oficiales del Icfes, el modelo acertó 42 sin recuperación de documentos (86 %) y 41 con ella (84 %), una diferencia que no es significativa (McNemar, *p* = 1,0). El resultado indica que un modelo pequeño y local resuelve bien preguntas de lectura, que la recuperación de documentos sirve para anclar la generación a las competencias oficiales más que para resolver preguntas, y que la validación automática reduce, pero no elimina, las preguntas defectuosas.

*Palabras clave:* Saber Pro, generación automática de preguntas, generación aumentada por recuperación, agentes conversacionales, modelos de lenguaje locales, evaluación educativa.

---

## Introducción

Saber Pro evalúa a los estudiantes que han aprobado al menos el 75 % de los créditos de su programa. Tiene cinco módulos genéricos (Lectura Crítica, Razonamiento Cuantitativo, Competencias Ciudadanas, Comunicación Escrita e Inglés) y módulos específicos según la carrera (Icfes, 2026a). El cuadernillo estándar de módulos genéricos trae 35 preguntas de Razonamiento Cuantitativo, 35 de Lectura Crítica, 35 de Competencias Ciudadanas, 55 de Inglés y una tarea de escritura, para resolver en 4 horas y 40 minutos (Icfes, 2026a).

El material oficial de práctica es escaso. El cuadernillo de Lectura Crítica publicado por el Icfes, por ejemplo, tiene 24 preguntas (Icfes, 2026b). Un modelo de lenguaje puede generar preguntas nuevas sin límite, pero también produce contenido que suena correcto y no lo es (Huang et al., 2025). En una pregunta de examen eso significa una clave mal marcada, dos opciones defendibles o ninguna opción correcta. Un estudiante que practica con esas preguntas aprende mal.

Este proyecto intenta resolver ese problema con tres decisiones: recuperar los documentos oficiales del Icfes para que cada pregunta parta de lo que el examen evalúa, poner un segundo agente a revisar cada pregunta antes de mostrarla y sacar la aritmética del modelo cuando la pregunta es cuantitativa. Además, el sistema debía funcionar en el portátil del estudiante, sin pagar por el uso de un servicio externo.

## Planteamiento del problema

El enunciado del proyecto señala seis obstáculos en la preparación para Saber Pro. La Tabla 1 muestra cómo responde a cada uno el sistema.

**Tabla 1**

*Obstáculos de la preparación para Saber Pro y respuesta del sistema*

| Obstáculo | Respuesta del sistema |
|---|---|
| Desconocimiento de la estructura y el enfoque del examen | Agente Orientador que responde dudas con base en la guía oficial y cita la fuente |
| Poca familiaridad con los módulos genéricos | Agente Generador de preguntas por módulo, competencia y dificultad |
| Manejo deficiente del tiempo | Simulacro cronometrado con el tiempo promedio por pregunta del examen real |
| Sobrecarga del último semestre | Sesiones cortas de práctica y retroalimentación inmediata |
| Falta de simulacros reales | Banco de preguntas validadas que permite simulacros sin esperar al modelo |
| Nervios y fatiga mental | Explicación de cada error, consejos y seguimiento del progreso por competencia |

*Nota.* Obstáculos tomados del enunciado del proyecto final (Opción 11).

## Objetivos

### Objetivo general

Desarrollar un prototipo funcional de asistente virtual, basado en agentes conversacionales y generación aumentada por recuperación, que genere, valide y califique preguntas tipo Saber Pro.

### Objetivos específicos

1. Construir una base de conocimiento vectorial con guías, marcos de referencia y cuadernillos del Icfes, que además acepte documentos y enlaces nuevos.
2. Diseñar agentes que generen preguntas por competencia, verifiquen la clave antes de mostrarlas, califiquen las respuestas del estudiante y expliquen sus errores.
3. Implementar una interfaz web configurable con práctica, simulacro cronometrado, orientación y seguimiento del progreso.
4. Evaluar el sistema midiendo cuántas preguntas generadas se aprueban, qué calidad tienen según una revisión humana y cuántas preguntas oficiales resuelve el modelo con y sin recuperación de documentos.

## Marco teórico y estado del arte

### Diseño centrado en evidencias

El Icfes construye sus pruebas con el diseño centrado en evidencias, que divide lo evaluado en competencias, afirmaciones, evidencias y tareas (Icfes, 2026b; Mislevy et al., 2003). Una afirmación dice qué debe saber hacer el evaluado; una evidencia, qué permite inferirlo, y una tarea es la pregunta concreta. Lectura Crítica, por ejemplo, evalúa tres afirmaciones: identificar contenidos locales (26 % de las preguntas), comprender cómo se articulan las partes de un texto (40 %) y reflexionar sobre su contenido y evaluarlo (34 %) (Icfes, 2026a). El sistema usa estas afirmaciones y sus porcentajes para decidir qué pregunta generar.

### Generación automática de preguntas

La generación automática de ítems produce preguntas de evaluación a partir de modelos o plantillas (Gierl y Haladyna, 2013). En su revisión sistemática, Kurdi et al. (2020) encontraron que la mayoría de los sistemas educativos generaba preguntas de recuerdo de datos y que la calidad de los distractores y la validación seguían sin resolverse. Los modelos de lenguaje actuales pueden redactar preguntas de comprensión e inferencia, pero traen el riesgo de inventar (Huang et al., 2025).

### Generación aumentada por recuperación (RAG)

En RAG, antes de generar, un recuperador busca fragmentos relevantes en una colección de documentos y se los pasa al modelo como contexto. Así mejora la precisión de los datos y se puede actualizar el conocimiento sin reentrenar el modelo (Lewis et al., 2020). Aquí la recuperación usa el modelo de embeddings multilingüe BGE-M3 (Chen et al., 2024) y la base vectorial ChromaDB.

### Cálculo con programas y autoconsistencia

Un modelo de lenguaje puede plantear bien un problema y aun así equivocarse en la cuenta. Gao et al. (2023) propusieron que el modelo escriba un programa y que un intérprete lo ejecute. Wang et al. (2023) mostraron que comparar varios razonamientos independientes mejora la exactitud. El generador de Razonamiento Cuantitativo de este proyecto usa las dos ideas: el modelo escribe fórmulas, Python las evalúa y otro agente plantea su propia fórmula para comparar.

### Modelos de lenguaje locales

Con Ollama se pueden ejecutar modelos abiertos y cuantizados en una GPU de consumo, sin costo por uso y sin enviar datos a terceros. El proyecto usa `qwen3.5:4b` en una NVIDIA GTX 1650 de 4 GB.

## Metodología y diseño

### Requisitos

**Funcionales.** RF1: cargar documentos (PDF, TXT, MD) y enlaces web e indexarlos. RF2: responder dudas sobre el examen citando la fuente. RF3: generar preguntas de selección múltiple por módulo, competencia y dificultad. RF4: validar cada pregunta antes de mostrarla. RF5: calificar y explicar la respuesta del estudiante. RF6: ofrecer simulacros con número de preguntas y tiempo configurables, y un reporte por competencia. RF7: cambiar modelo, servidor, temperatura, top-k y fragmentación sin tocar el código.

**No funcionales.** Correr en un portátil con hardware modesto, basar las respuestas en fragmentos recuperados, tener una interfaz web en español fácil de usar y poder instalarse siguiendo una guía.

### Corpus

El corpus son 13 documentos del Icfes de tres tipos (Tabla 2). Los cuadernillos sirven de ejemplo de estilo al Generador y de fuente de preguntas oficiales para la evaluación. Cuando el sistema resuelve esas mismas preguntas, no puede consultarlos.

**Tabla 2**

*Corpus de la base de conocimiento*

| Tipo | Documentos | Uso |
|---|---|---|
| Guía de orientación | Módulos genéricos 2026-2 (Icfes, 2026a) | Estructura, tiempos, competencias y porcentajes |
| Marcos de referencia | Lectura Crítica (Icfes, 2021), Razonamiento Cuantitativo (Icfes, 2023b), Competencias Ciudadanas (Icfes, 2018a), Comunicación Escrita (Icfes, 2019), Inglés (Icfes, 2023a) | Afirmaciones y evidencias que guían la generación |
| Guía específica | Diseño de Software 2026-2 (Icfes, 2026c) | Módulo específico de demostración |
| Cuadernillos de preguntas | Lectura Crítica (Icfes, 2026b), Competencias Ciudadanas (Icfes, 2018b), Inglés (Icfes, 2024) y otros tres | Ejemplos de estilo y preguntas oficiales para la evaluación |

*Nota.* Los documentos se usan con fines académicos, según los términos de uso del Icfes, y no se publican en el repositorio.

### Arquitectura

La Figura 1 resume la arquitectura. La lógica (paquete `saberpro`) no depende de la interfaz (paquete `ui`), de modo que la interfaz se puede cambiar sin tocar los agentes.

**Figura 1**

*Arquitectura del asistente*

```mermaid
flowchart LR
    U[Estudiante] --> UI[Interfaz Streamlit]
    UI --> O[Orientador]
    UI --> G[Generador]
    UI --> E[Evaluador]
    UI --> S[Simulacro]
    G --> V[Validador]
    V -- rechazada con motivos --> G
    V -- aprobada --> B[(Banco de preguntas)]
    S --> B
    O & G & E --> R[Recuperador RAG]
    R --> DB[(ChromaDB)]
    I[Ingesta PDF / URL] --> C[Fragmentación] --> EM[Embeddings BGE-M3] --> DB
    G -- Razonamiento Cuantitativo --> CAL[Evaluador seguro de fórmulas]
    O & G & V & E --> LLM[qwen3.5:4b en Ollama]
```

*Nota.* Elaboración propia.

### Recuperación (RAG)

Los PDF se leen por bloques con PyMuPDF para respetar las columnas. Se descartan las páginas de créditos, los índices y los pies de página, y el texto se corta por párrafos y oraciones en fragmentos de 1.000 caracteres con 150 de solapamiento. Cada fragmento guarda su página para poder citarla. Los 13 documentos dan 962 fragmentos. BGE-M3 convierte cada uno en un vector de 1.024 dimensiones; corre en la CPU porque, si comparte la GPU de 4 GB con el modelo de lenguaje, el proceso falla por falta de memoria. Los vectores se guardan en ChromaDB con similitud coseno, y las búsquedas se filtran por módulo y tipo de documento.

### Agentes

**Tabla 3**

*Agentes del sistema*

| Agente | Función | Salida |
|---|---|---|
| Orientador | Responde dudas sobre el examen solo con los fragmentos recuperados; si la información no está, lo dice | Respuesta con citas |
| Generador | Recupera la afirmación evaluada y un ejemplo oficial de estilo; redacta una pregunta nueva | Pregunta en JSON estructurado |
| Validador | Sin conocer la clave, juzga cada opción como correcta o incorrecta; aprueba solo si hay exactamente una correcta y coincide con la clave | Aprobada o rechazada con motivos |
| Evaluador | Califica la respuesta del estudiante; si falla, explica el error y da un consejo | Retroalimentación |
| Resolutor | Resuelve preguntas con o sin RAG (se usa en la evaluación del sistema) | Respuesta y razonamiento |

*Nota.* Todos los agentes responden en un esquema JSON definido con Pydantic que el modelo está obligado a seguir.

Si el Validador rechaza una pregunta, el Generador recibe los motivos y lo intenta otra vez, hasta tres veces. Cada paso queda en una traza (agente, acción, segundos y tokens) que la interfaz muestra al estudiante.

### Razonamiento Cuantitativo: el modelo plantea, el código calcula

En las primeras pruebas, el modelo marcó claves con cuentas equivocadas y en una ocasión pidió restar pesos de porcentajes. Por eso, en este módulo el modelo ya no escribe números. Escribe la situación, la fórmula correcta con variables y tres fórmulas que reproducen errores típicos de un estudiante. Un evaluador construido sobre el árbol sintáctico de Python, sin `eval()`, calcula las cuatro opciones, comprueba que cada dato aparezca en el texto y que no haya dos opciones iguales, y pone la clave en una posición al azar. Luego el Validador escribe su propia fórmula sin ver la del Generador; la pregunta se aprueba solo si las dos dan el mismo resultado.

### Salvaguardas

El sistema tiene cinco salvaguardas: salida JSON validada con un esquema; reglas fijas (cuatro opciones distintas, contexto suficiente, nada de "todas las anteriores"); la verificación a ciegas del Validador; un Orientador que solo responde con lo que está en los documentos, y una interfaz que oculta el veredicto del Validador y el cálculo hasta que el estudiante responde.

### Configuración e interfaz

El servidor del modelo, el modelo de lenguaje, el de embeddings, la temperatura, el tamaño de contexto, el top-k y la fragmentación se ajustan en un archivo `.env` y en la barra lateral de la aplicación. La interfaz, hecha con Streamlit, tiene seis páginas: Orientación, Práctica, Simulacro, Mi progreso, Documentos y Revisión.

## Desarrollo iterativo: hallazgos

Buena parte del diseño salió de probar con el modelo real y corregir lo que fallaba. La Tabla 4 resume esos ajustes.

**Tabla 4**

*Hallazgos del desarrollo y ajustes aplicados*

| Problema observado | Ajuste |
|---|---|
| Sin RAG ni validación, una de dos preguntas tenía la clave marcada en una opción que contradecía el texto | Se incorporaron RAG y el agente Validador |
| El modo de razonamiento del modelo escribía cientos de tokens en inglés antes de responder | Se desactivó ese modo (`think=false`) |
| El Validador, obligado a escoger una opción, aprobó una pregunta en la que ninguna opción era correcta | Validación opción por opción, que admite "ninguna correcta" |
| El Generador usaba como distractores afirmaciones verdaderas pero incompletas | Regla: cada distractor debe ser falso por una razón concreta del texto |
| En Razonamiento Cuantitativo el modelo calculaba mal las claves | El modelo plantea fórmulas y Python calcula |
| Una pregunta pedía el "porcentaje de disminución" y la fórmula calculaba lo que quedaba | Doble planteamiento independiente entre Generador y Validador |
| Reglas automáticas demasiado estrictas (redondeo, números escritos en palabras) descartaban preguntas válidas | Ajuste automático de decimales, reconocimiento de números en palabras y comparación con valores sin redondear |
| La interfaz mostraba el veredicto del Validador antes de que el estudiante respondiera | El veredicto y el cálculo se muestran solo después de responder |

*Nota.* Elaboración propia a partir de las pruebas del 30 de noviembre al 3 de diciembre de 2026.

## Caso de estudio y resultados

### Entorno de pruebas

Las pruebas se hicieron en un portátil con procesador AMD Ryzen 5 5600H, 16 GB de RAM y una GPU NVIDIA GTX 1650 de 4 GB, con Windows y Ollama. El modelo `qwen3.5:4b` ocupa 3,7 GB, no cabe entero en la GPU y se reparte mitad en CPU y mitad en GPU; genera 14,7 tokens por segundo. La versión de 2.000 millones de parámetros llega a 36,6 tokens por segundo, pero en la prueba preliminar sus preguntas no tenían un texto base real y la clave era discutible, así que se descartó.

### Generación del banco de preguntas

Se generaron preguntas para los cuatro módulos genéricos de selección múltiple, rotando competencias y dificultades. De 40 intentos, 33 terminaron en una pregunta aprobada por el Validador (82,5 %). La Tabla 5 muestra el detalle por módulo.

**Tabla 5**

*Preguntas aprobadas por módulo*

| Módulo | Aprobadas / intentos | Tasa de aprobación |
|---|---|---|
| Lectura Crítica | 11 / 11 | 100 % |
| Competencias Ciudadanas | 6 / 6 | 100 % |
| Inglés | 6 / 6 | 100 % |
| Razonamiento Cuantitativo | 10 / 17 | 59 % |
| **Total** | **33 / 40** | **82,5 %** |

*Nota.* Cada intento admite hasta tres rondas de generación y validación. Los 10 primeros intentos se hicieron antes de ajustar las reglas de cálculo.

En Razonamiento Cuantitativo la dificultad pesa mucho: se aprobaron 6 de 6 preguntas de dificultad baja, 4 de 6 de dificultad media y ninguna de las 5 de dificultad alta. En los 30 intentos registrados en detalle, cada intento necesitó en promedio 1,63 rondas, 120 segundos y 882 tokens; en Razonamiento Cuantitativo, 2,08 rondas. Parte de esos tiempos se midió con dos generaciones corriendo a la vez en la misma GPU. Por separado, las preguntas de dificultad baja tardaron entre 38 y 60 segundos.

### Revisión humana del banco

Que el Validador apruebe una pregunta no garantiza que esté bien. Para saberlo, el autor revisó las 33 preguntas del banco y anotó, en cada una, si la clave era correcta (sí, no o dudosa), si la pregunta evaluaba la competencia que indicaba y una calidad de 1 (inservible) a 5 (comparable a una pregunta oficial). La Tabla 6 resume la revisión.

**Tabla 6**

*Resultados de la revisión humana*

| Módulo | Revisadas | Clave correcta | Clave incorrecta | Clave dudosa | Evalúa la competencia | Calidad (1–5) |
|---|---|---|---|---|---|---|
| Lectura Crítica | 11 | 11 (100 %) | 0 | 0 | 54,5 % | 3,45 |
| Competencias Ciudadanas | 6 | 6 (100 %) | 0 | 0 | 100 % | 4,00 |
| Razonamiento Cuantitativo | 10 | 7 (70 %) | 1 | 2 | 40 % | 2,60 |
| Inglés | 6 | 4 (66,7 %) | 1 | 1 | 66,7 % | 2,67 |
| **Total** | **33** | **28 (84,8 %)** | **2** | **3** | **60,6 %** | **3,15** |

*Nota.* Revisión hecha por un solo evaluador, el autor. Las preguntas dudosas se cuentan como no correctas.

Los resultados se separan en dos grupos. Competencias Ciudadanas salió bien en todo: las seis claves eran correctas, todas las preguntas evaluaban la competencia y la calidad promedio fue de 4. Lectura Crítica también tuvo las once claves correctas, pero casi la mitad de las preguntas no evaluaba la afirmación que decía: una pregunta etiquetada como "contenidos locales" pedía, por ejemplo, relacionar partes del texto. Razonamiento Cuantitativo e Inglés quedaron por debajo, con claves incorrectas o dudosas en tres y dos preguntas respectivamente y calidades cercanas a 2,6.

El Validador evita la mayoría de las claves erróneas, pero no las de todos los módulos por igual. Además, no revisa si la pregunta corresponde a la competencia indicada; ese es un hueco del diseño, no del modelo.

### Evaluación con preguntas oficiales del Icfes

Para medir qué tan bien resuelve el modelo preguntas reales y cuánto le aporta el RAG, se extrajeron 49 preguntas oficiales con su clave: 24 de Lectura Crítica (Icfes, 2026b) y 25 de Competencias Ciudadanas (Icfes, 2018b). El agente Resolutor las contestó con temperatura 0 de dos maneras: sin RAG y con RAG. Con RAG consultaba solo guías y marcos de referencia, nunca los cuadernillos, que contienen las mismas preguntas con su respuesta. Razonamiento Cuantitativo quedó fuera porque sus tablas y gráficas se pierden al extraer el texto del PDF. La diferencia entre las dos condiciones se probó con la prueba exacta de McNemar para datos pareados (McNemar, 1947).

**Tabla 7**

*Exactitud del modelo sobre preguntas oficiales del Icfes*

| Módulo | Sin RAG | Con RAG | Tiempo promedio sin RAG | Tiempo promedio con RAG |
|---|---|---|---|---|
| Lectura Crítica (24) | 19 (79 %) | 19 (79 %) | 12,0 s | 21,6 s |
| Competencias Ciudadanas (25) | 23 (92 %) | 22 (88 %) | 8,9 s | 17,1 s |
| **Total (49)** | **42 (86 %)** | **41 (84 %)** | **10,4 s** | **19,3 s** |

*Nota.* El azar, con cuatro opciones, da 25 %. Hubo dos preguntas que el modelo acertó solo sin RAG y una que acertó solo con RAG; prueba de McNemar, *p* = 1,0.

El modelo acertó el 86 % de las preguntas oficiales sin ayuda, muy por encima del azar. Con RAG no le fue mejor: acertó una pregunta menos y tardó casi el doble. Seis preguntas (cuatro de Lectura Crítica y dos de Competencias Ciudadanas) las falló en las dos condiciones.

La explicación más probable es que estas preguntas se responden con el texto que traen. Los marcos de referencia describen qué evalúa cada competencia, no cuál es la respuesta de una pregunta en particular, y para un modelo que ya lee bien, ese contexto extra no agrega información útil y sí agrega texto que procesar. Esto no quiere decir que el RAG sobre en el sistema: su función está en el Generador, para que cada pregunta parta de una afirmación oficial, y en el Orientador, para responder datos como el número de preguntas o la duración del examen, que el modelo no tiene por qué saber.

El 86 % también importa para el diseño: el Validador funciona resolviendo las preguntas, y este resultado muestra que el modelo es un resolutor razonable de preguntas de lectura. Es coherente con el 84,8 % de claves correctas que encontró la revisión humana.

## Discusión

La combinación de RAG, salida estructurada y un agente que verifica antes de mostrar permitió que un modelo pequeño aprobara 33 de 40 intentos de generación, con uno a tres minutos por pregunta en una GPU de 4 GB. Validar cuesta tiempo, y por eso el sistema guarda las preguntas aprobadas en un banco: el simulacro las toma de ahí y no tiene que esperar al modelo.

La revisión humana matiza ese 82,5 %. De las preguntas aprobadas, cinco tenían la clave incorrecta o dudosa, todas en Razonamiento Cuantitativo e Inglés. En Inglés, el Generador escribe en inglés a partir de instrucciones en español y el Validador revisa en ese mismo cruce de idiomas, lo que pudo afectar a ambos. En Razonamiento Cuantitativo, hacer los cálculos con código acabó con los errores de aritmética, pero no con los planteamientos ambiguos, y en dificultad alta no se aprobó ninguna pregunta. El sistema prefiere descartar a mostrar una pregunta dudosa, y eso le resta preguntas difíciles.

El problema de pertinencia es más serio de lo que parecía durante el desarrollo: solo el 60,6 % de las preguntas evaluaba la competencia indicada. El Generador escribe preguntas razonables, pero no siempre para la afirmación que se le pide, y nadie lo revisa. Un paso de validación que compare la pregunta con la afirmación oficial recuperada podría reducir ese desajuste.

La evaluación con preguntas oficiales no mostró beneficio del RAG para resolver preguntas, con una muestra de 49 y diferencias de una o dos preguntas. Haría falta una muestra mayor, con módulos como Razonamiento Cuantitativo o con preguntas que dependan de conocimientos de la Constitución, para ver si en algún tipo de pregunta el contexto sí ayuda.

Quedan otras limitaciones. El Validador usa el mismo modelo que el Generador, así que los dos pueden coincidir en un error. La revisión la hizo una sola persona, el autor. Las preguntas con tablas o gráficas no entraron en la evaluación. Comunicación Escrita, que no es de selección múltiple, solo se atiende con el Orientador.

## Conclusiones y trabajo futuro

1. Un asistente de preparación para Saber Pro puede funcionar por completo en un portátil con una GPU de 4 GB, usando un modelo abierto de 4.000 millones de parámetros.
2. El modelo resolvió el 86 % de 49 preguntas oficiales de Lectura Crítica y Competencias Ciudadanas sin ayuda. Recuperar los marcos de referencia no mejoró ese resultado (84 %, *p* = 1,0). En este sistema, el RAG sirve para anclar la generación a las competencias oficiales y para responder dudas sobre el examen, no para resolver preguntas.
3. La validación a ciegas por un segundo agente dejó 84,8 % de claves correctas en las preguntas aprobadas: 100 % en Lectura Crítica y Competencias Ciudadanas, y menos en Razonamiento Cuantitativo (70 %) e Inglés (66,7 %).
4. Hacer las cuentas con código eliminó los errores aritméticos en Razonamiento Cuantitativo. Los problemas de varios pasos y la dificultad alta siguen sin resolverse con un modelo de este tamaño.
5. El punto más débil es la pertinencia: el 39,4 % de las preguntas no evaluaba la competencia indicada, y ningún agente lo revisa hoy.

Como trabajo futuro se propone agregar al Validador una revisión de pertinencia frente a la afirmación oficial; usar un modelo distinto, o más grande, como Validador; ejecutar el sistema en un servidor con GPU de 6 GB o más; ampliar la evaluación con más revisores, más módulos y estudiantes reales, e incluir preguntas con tablas y gráficas. Para atender a varios usuarios, el sistema podría publicarse como servicio, con una API y una cola de tareas (Tabla 8).

**Tabla 8**

*Escalabilidad propuesta*

| Escala | Interfaz | Procesamiento | Modelos y datos |
|---|---|---|---|
| Prototipo actual | Streamlit | En la misma aplicación | Ollama en portátil, ChromaDB local |
| Varios usuarios | Streamlit o web propia | API FastAPI y cola de tareas | Ollama en servidor con GPU de 6 GB, banco amplio |
| Institucional | Web o integración con Moodle | FastAPI con varios procesos | Servidor de inferencia con más GPU, base vectorial en servidor |

*Nota.* Elaboración propia.

## Referencias

Chen, J., Xiao, S., Zhang, P., Luo, K., Lian, D. y Liu, Z. (2024). *BGE M3-Embedding: Multi-lingual, multi-functionality, multi-granularity text embeddings through self-knowledge distillation* (arXiv:2402.03216). arXiv. https://doi.org/10.48550/arXiv.2402.03216

Gao, L., Madaan, A., Zhou, S., Alon, U., Liu, P., Yang, Y., Callan, J. y Neubig, G. (2023). PAL: Program-aided language models. En *Proceedings of the 40th International Conference on Machine Learning* (pp. 10764–10799). PMLR.

Gierl, M. J. y Haladyna, T. M. (Eds.). (2013). *Automatic item generation: Theory and practice*. Routledge.

Huang, L., Yu, W., Ma, W., Zhong, W., Feng, Z., Wang, H., Chen, Q., Peng, W., Feng, X., Qin, B. y Liu, T. (2025). A survey on hallucination in large language models: Principles, taxonomy, challenges, and open questions. *ACM Transactions on Information Systems, 43*(2), 1–55. https://doi.org/10.1145/3703155

Instituto Colombiano para la Evaluación de la Educación. (2018a). *Marco de referencia para la evaluación: Prueba de competencias ciudadanas*. Icfes.

Instituto Colombiano para la Evaluación de la Educación. (2018b). *Módulo de Competencias Ciudadanas: Cuadernillo de preguntas. Saber Pro*. Icfes.

Instituto Colombiano para la Evaluación de la Educación. (2019). *Marco de referencia del módulo de comunicación escrita: Saber Pro y TyT*. Icfes.

Instituto Colombiano para la Evaluación de la Educación. (2021). *Marco de referencia de la prueba de Lectura Crítica: Saber 11.°, Saber TyT y Saber Pro*. Icfes.

Instituto Colombiano para la Evaluación de la Educación. (2023a). *Módulo Inglés: Saber 11.°, Saber TyT y Saber Pro. Marco de referencia para la evaluación*. Icfes.

Instituto Colombiano para la Evaluación de la Educación. (2023b). *Módulo Razonamiento Cuantitativo: Saber Pro y Saber TyT. Marco de referencia para la evaluación*. Icfes.

Instituto Colombiano para la Evaluación de la Educación. (2024). *Módulo Inglés: Cuadernillo de preguntas. Saber Pro*. Icfes.

Instituto Colombiano para la Evaluación de la Educación. (2026a). *Guía de orientación del examen Saber Pro: Módulos de competencias genéricas. Aplicación 2026-2*. Icfes. https://www.icfes.gov.co

Instituto Colombiano para la Evaluación de la Educación. (2026b). *Módulo Lectura Crítica: Cuadernillo de preguntas. Saber Pro*. Icfes.

Instituto Colombiano para la Evaluación de la Educación. (2026c). *Módulo Diseño de Software: Guía de orientación. Saber Pro 2026-2*. Icfes.

Kurdi, G., Leo, J., Parsia, B., Sattler, U. y Al-Emari, S. (2020). A systematic review of automatic question generation for educational purposes. *International Journal of Artificial Intelligence in Education, 30*(1), 121–204. https://doi.org/10.1007/s40593-019-00186-y

Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W., Rocktäschel, T., Riedel, S. y Kiela, D. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. En *Advances in Neural Information Processing Systems 33* (pp. 9459–9474). Curran Associates.

McNemar, Q. (1947). Note on the sampling error of the difference between correlated proportions or percentages. *Psychometrika, 12*(2), 153–157. https://doi.org/10.1007/BF02295996

Mislevy, R. J., Almond, R. G. y Lukas, J. F. (2003). *A brief introduction to evidence-centered design* (Research Report RR-03-16). Educational Testing Service.

Wang, X., Wei, J., Schuurmans, D., Le, Q., Chi, E., Narang, S., Chowdhery, A. y Zhou, D. (2023). Self-consistency improves chain of thought reasoning in language models. En *International Conference on Learning Representations (ICLR 2023)*.

---

## Anexo A. Tecnologías utilizadas

| Componente | Tecnología |
|---|---|
| Lenguaje | Python 3.13 |
| Modelo de lenguaje | `qwen3.5:4b` ejecutado con Ollama |
| Embeddings | `bge-m3` (1.024 dimensiones) ejecutado en CPU con Ollama |
| Base vectorial | ChromaDB (persistente, similitud coseno) |
| Lectura de PDF | PyMuPDF |
| Esquemas y salida estructurada | Pydantic |
| Interfaz | Streamlit |
| Control de versiones | Git y GitHub |

## Anexo B. Guía de instalación

La guía completa está en el archivo `README.md` del repositorio: https://github.com/luisAbadU/asistente_SaberPro. En resumen:

1. Instalar Python (3.11 a 3.13) y Ollama.
2. Crear un entorno virtual e instalar las dependencias: `pip install -r requirements.txt`.
3. Copiar `.env.example` como `.env`.
4. Descargar los modelos: `ollama pull qwen3.5:4b` y `ollama pull bge-m3`.
5. Verificar el entorno: `python -m scripts.verificar_entorno`.
6. Poner los documentos del Icfes en la carpeta `corpus` e indexarlos: `python -m scripts.indexar_corpus`.
7. Abrir la aplicación: `streamlit run app.py`.

## Anexo C. Reproducción del caso de estudio

| Paso | Comando | Resultado |
|---|---|---|
| Generar el banco | `python -m scripts.generar_banco --por-modulo 6` | `data/banco_preguntas.json` y `data/registro_banco.csv` |
| Extraer preguntas oficiales | `python -m scripts.extraer_icfes` | `data/preguntas_icfes.json` |
| Evaluar con y sin RAG | `python -m scripts.evaluar_icfes` | `data/evaluacion_icfes.csv` y `data/evaluacion_resumen.json` |
| Revisión humana | Página Revisión de la aplicación | `data/revision_banco.json` |
