# Corrective RAG (CRAG) — proyecto11

El RAG básico responde siempre con los 4 fragmentos más parecidos, sirvan o no. El CRAG
comprueba primero si sirven y, cuando no, reescribe la consulta y busca en la web. La prueba
de entrega (diagrama, tabla de las 15 preguntas, traza y reranking) está en
[entrega_crag.md](entrega_crag.md).

## Piezas

| Pieza | Archivo | Qué hace |
| --- | --- | --- |
| Base de datos | [docker-compose.yml](../docker-compose.yml) (servicio `db`; ver [docker.md](docker.md)), [rag/schema.sql](../rag/schema.sql) | PostgreSQL 16 + pgvector en el puerto 5435. Tabla `fragmentos` (contenido, `vector(1536)`, metadata JSONB), índice HNSW coseno, función `buscar_fragmentos_similares` (`SECURITY INVOKER`) y rol `rag_app` sin privilegios |
| Documentos | [data/conocimiento/](../data/conocimiento/) | 9 documentos `.md` con cabecera `tipo`/`titulo` (detalle abajo) |
| Ingesta | [rag/ingesta.py](../rag/ingesta.py) | Trocea por secciones `##` (las largas, por palabras con solapamiento), embeddings `text-embedding-3-small`, `DELETE` + `INSERT` por documento (idempotente) |
| Embeddings | [llm/embeddings.py](../llm/embeddings.py) | Único punto que pide embeddings a OpenAI |
| Recuperación | [rag/recuperador.py](../rag/recuperador.py) | `recuperar(pregunta, k)` → `list[Fragmento]` con `cita` = `archivo › sección` |
| RAG básico | [rag/basico.py](../rag/basico.py) | Top-4 → generar con salida estructurada y fuentes validadas. Sin evaluación ni umbral (línea base) |
| Búsqueda web | [rag/web.py](../rag/web.py) | Tavily, 3 resultados `{url, titulo, contenido}` |
| Grafo CRAG | [grafos/v5_crag.py](../grafos/v5_crag.py) | Nodos `recuperar`, `reordenar` (extra), `evaluar_documentos`, `reescribir_consulta`, `buscar_web`, `generar` |
| Preguntas | [rag/preguntas.py](../rag/preguntas.py) | 15 casos: 6 internas, 5 externas, 4 ambiguas o fuera de tema |
| Comparativa | [scripts/comparativa_crag.py](../scripts/comparativa_crag.py) | Ejecuta básico, CRAG y CRAG + reranking, juez LLM y genera la entrega |
| Pruebas | [tests/test_crag.py](../tests/test_crag.py) | Rutas del grafo, límite de reintentos, fuentes inventadas, reranking, diagrama y troceado (sin red) |

## Base de conocimiento

| Archivo | Tipo | Contenido |
| --- | --- | --- |
| `politicas.md` | politica | Devoluciones, cambio de titular, cancelaciones, agotadas, contacto |
| `politica_entradas_digitales.md` | politica | QR, reenvío, reventa, menores, límite de compra |
| `politica_privacidad_datos.md` | politica | Datos personales, comunicaciones, derechos |
| `preguntas_frecuentes.md` | faq | Pagos, registro, asientos, facturas, móvil perdido, descuentos |
| `recinto_roig_arena.md` | recinto | Valencia: accesos, horarios, objetos prohibidos, normas |
| `recinto_wizink_center.md` | recinto | Madrid: accesos, horarios, objetos prohibidos, normas |
| `recinto_palau_sant_jordi.md` | recinto | Barcelona: accesos, horarios, objetos prohibidos, normas |
| `festival_indie_fest_valencia.md` | festival | EV004: entradas, pulsera, cashless, edad, cartel |
| `festival_brisa_del_sur.md` | festival | Málaga (ficticio): abonos, acampada, devoluciones, edad |

Los recintos son reales y sus normas internas son **inventadas** para el ejercicio. A propósito,
ningún documento habla de **transporte público, aparcamiento, direcciones ni accesibilidad**:
así las preguntas externas necesitan la web y «¿hay parking?» sigue sin respuesta interna.
`data/policies.md` no se toca (lo usan la cadena LCEL, el agente y los grafos v2–v4).

Cada fragmento lleva en `metadata` el documento de origen y su tipo:
`{documento, archivo, tipo, titulo, seccion, chunk, total_chunks}`. Resultado de la ingesta:
51 fragmentos (politica 15, faq 8, recinto 15, festival 13).

## El grafo

```text
START → recuperar ─(reranking)→ reordenar ─┐
            │                              ▼
            └────────────────────► evaluar_documentos ◄──────────┐
                                           │                     │
                     ┌──(todos relevantes)─┤                     │
                     ▼                     ▼ (alguno irrelevante)│
                  generar ◄──(límite)── reescribir_consulta      │
                     │     ◄─(no buscable)──┘   │ (buscable)     │
                     ▼                          ▼                │
                    END                     buscar_web ──────────┘
```

| Nodo | Responsabilidad | Salida estructurada |
| --- | --- | --- |
| `recuperar` | k fragmentos de pgvector (4; con reranking, 8 candidatos) | — |
| `reordenar` (extra) | Puntúa cada candidato de 0 a 10 y deja los 4 mejores | `PuntuacionDocumento` |
| `evaluar_documentos` | Califica cada documento pendiente: relevante sí/no + motivo. Acumula los relevantes | `EvaluacionDocumento` |
| `reescribir_consulta` | Consulta para buscador (con recinto y ciudad); `buscable=false` si es ambigua o ajena a EventHub. Suma un intento | `ConsultaReescrita` |
| `buscar_web` | Tavily con la consulta reescrita; los resultados (W1, W2…) vuelven a evaluarse | — |
| `generar` | Responde solo con los relevantes, citando cada dato con `[I1]` (interno) o `[W1]` (web) | `RespuestaCitada` |

Decisiones:

- **Tras evaluar fragmentos internos**: si todos son relevantes → `generar`; si alguno es irrelevante o no hay ninguno relevante → `reescribir_consulta` (lo que pide el enunciado).
- **Tras evaluar resultados web**: basta con que alguno sea relevante para generar (exigir que lo sean todos haría buscar otra vez casi siempre).
- **Límite**: `MAX_INTENTOS = 2` reescrituras. Al llegar, se genera con lo que haya. Además, `recursion_limit=25` en la invocación como red de seguridad.
- **No buscable**: una pregunta ambigua («¿Cuánto cuesta?») o fuera de tema («receta de paella») no se manda a la web: la web siempre encuentra *algo* y el asistente acabaría respondiendo lo que no debe.
- **Sin contexto relevante**, `generar` devuelve un mensaje fijo sin llamar al LLM.
- **Citas**: el modelo devuelve los ids usados; el código descarta cualquier id que no estuviera en el contexto y construye la lista «Fuentes» con `interno: archivo › sección` o `web: URL`. Si un documento interno y uno web se contradicen, manda el interno.

## Comandos

```bash
docker compose up -d db                    # solo la BD: contenedor rag_pgvector_p12, puerto 5435 (aplica rag/schema.sql con el volumen vacío)
python -m rag.ingesta                      # 9 documentos → 51 fragmentos (idempotente; con `docker compose up -d` lo hace el servicio ingesta)
python -m rag.basico "¿Qué objetos están prohibidos en el WiZink Center?"
python -m grafos.v5_crag "¿Cómo llego en metro al WiZink Center?"              # traza + respuesta
python -m grafos.v5_crag --reranking "¿Qué pasa si pierdo la pulsera en el Indie Fest Valencia?"
python scripts/generar_diagramas.py        # grafos/diagramas/v5_crag(.mmd/.png) y v5_crag_reranking
python scripts/comparativa_crag.py         # → docs/entrega_crag.md y docs/resultados_crag.json
python scripts/comparativa_crag.py --solo-informe   # rehace el informe desde el JSON (aplica REVISIONES_MANUALES)
pytest tests/test_crag.py                  # sin OpenAI, PostgreSQL ni Tavily
```

Variables nuevas en `.env`: `TAVILY_API_KEY` (obligatoria para `buscar_web`), `DATABASE_URL`
(por defecto `postgresql://rag_app:rag_app_pass@localhost:5435/rag`), y opcionales
`OPENAI_EMBEDDING_MODEL` y `OPENAI_MODEL_JUEZ` (juez de la comparativa, por defecto `gpt-4.1`).

## Cómo se evalúa la comparativa

- **Cita la fuente**: se comprueba en código (fuentes validadas no vacías). Si el sistema dice que no tiene la información, no hay nada que citar: «—».
- **Correcta** cuando el sistema responde que no tiene información: regla fija (correcta solo en las ambiguas o fuera de tema; incorrecta en internas y externas). Así no depende del juez, que en una primera ejecución fue incoherente en estos casos.
- **Correcta** (resto de casos) y **se inventa algo**: un juez LLM con salida estructurada (`Veredicto`) recibe la pregunta, el criterio del caso, los documentos que vio el sistema y su respuesta. «Inventa» = afirma un dato que no está en esos documentos. Los veredictos y sus explicaciones quedan en `docs/resultados_crag.json` para revisarlos a mano. Las correcciones tras la revisión manual están en `REVISIONES_MANUALES` del script y se listan en el informe.

## Resultados (resumen de entrega_crag.md)

- RAG básico 9/15 correctas (internas 6/6, externas 0/5, ambiguas 3/4); CRAG 15/15. Ninguno inventa datos.
- El RAG básico falla en las externas porque los 4 fragmentos del recinto no hablan de transporte, y en «¿Cuánto cuesta?» responde con el precio de un festival cualquiera.
- Con fragmentos por sección, el top-4 casi nunca es relevante entero, así que la regla del enunciado manda también las preguntas internas a la web (8 búsquedas). La respuesta sigue saliendo del documento interno, que manda sobre la web.
- El reranking sube la precisión del top-4 en las internas (33 % → 42 %) pero no cambia el número de aciertos.

## Limitaciones

- Una llamada al LLM por documento evaluado (en paralelo con `batch`): el CRAG cuesta varias llamadas más que el RAG básico y tarda más.
- La web cambia: las respuestas externas pueden variar entre ejecuciones.
- El juez es otro LLM; por eso se guardan sus explicaciones y la tabla se revisa a mano.
- Sin endpoint en la API: el CRAG se usa desde la línea de comandos y los scripts.
