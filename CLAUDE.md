# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

EventHub customer-support assistant (ticketing platform) built with LangChain + FastAPI, plus a parallel LangGraph re-implementation in `grafos/`. Code, identifiers, comments, docs and commit messages are in **Spanish** — keep that convention. Full docs live in `docs/` (arquitectura, funcionamiento, api, datos, pruebas, tutorials). `tutorial/` (CRAG step-by-step, linked from the README) and `referencias/` exist locally but are gitignored.

## Commands

```bash
# .venv was copied from proyecto4: its activate/pip point to ../proyecto4/.venv.
# Use this project's interpreter explicitly:
.venv/bin/python -m pip install -r requirements.txt   # pinned versions
.venv/bin/python -m pytest
cp .env.example .env                     # needs OPENAI_API_KEY; OPENAI_MODEL defaults to gpt-4.1-mini

uvicorn main:app --reload --port 9000    # or: python main.py  (port 9000, not 8000)
# no test calls OpenAI, Tavily, PostgreSQL or Langfuse (fakes injected)
.venv/bin/python -m pytest tests/test_grafos.py::test_v4_diagrama   # single test

python scripts/demo_conversacion.py      # 9-turn demo → docs/conversacion_prueba.md (needs API key)
python scripts/demo_grafos.py            # LangGraph delivery demo → docs/entrega_langgraph.md (needs API key)
python scripts/generar_diagramas.py      # grafos/diagramas/v1,v4 .mmd (offline) + .png (uses mermaid.ink, needs internet)
python -m grafos.v1_grafo_simple | v2_chatbot | v3_memoria --demo | v4_herramientas

# Docker (docs/docker.md): everything with one command — db (pgvector) → ingesta (rag.ingesta --si-vacia) → app (FastAPI :9000)
mkdir -p salidas/audio && docker compose up -d --build   # rebuild after code changes; app reads .env via env_file
docker compose up -d db                  # only the DB, to run uvicorn/scripts/tests locally against localhost:5435

# Proyecto11 (CRAG): needs Docker, OPENAI_API_KEY and TAVILY_API_KEY
python -m rag.ingesta [--si-vacia]       # data/conocimiento → pgvector (--si-vacia: skip if table has rows)
python -m rag.basico "pregunta"          # baseline RAG (top-4)
python -m grafos.v5_crag [--reranking] "pregunta"   # prints trace + answer with sources
python scripts/comparativa_crag.py       # 15 questions × 3 systems + LLM judge → docs/entrega_crag.md + entrega/ (~75 s)
python scripts/comparativa_crag.py --solo-informe   # rebuild report from docs/resultados_crag.json, no API calls

# Proyecto12 (multimodal v6): OPENAI + TAVILY + LANGFUSE_* keys, pgvector up and ingested
python scripts/generar_muestras.py [--sin-audio]  # muestras/: ticket .jpg + poster .png (Pillow), nota_voz.wav (TTS)
python -m grafos.v6_multimodal           # CLI: /imagen <ruta> [texto], /audio <ruta>, /hilo, /historial
python scripts/demo_multimodal.py        # → docs/entrega_multimodal.md + entrega/proyecto12/ (exits if keys missing)
python scripts/coste_conversacion.py <thread_id> [--turnos N] [--json]   # per-conversation cost from Langfuse
# Web pages: /multimodal-chat (sample buttons) and /multimodal-libre (open chat + demo script panel)
# API: POST /multimodal, GET /multimodal/coste/{thread_id}, GET /muestras/{nombre}
# Containers: rag_pgvector_p12 (volume proyecto12_pgdata_p12), eventhub_ingesta_p12 (one-shot, Exited 0 is normal),
# eventhub_app_p12 (image eventhub-p12:latest, only `app` has `build:`; DATABASE_URL overridden to db:5432).
# Host port 5435 is shared with proyecto11's rag_pgvector_p11 and 9000 with a local uvicorn: stop the other first.
# In Docker, data/ lives in the image (reservations don't touch the repo's events.json) and ./salidas is bind-mounted.
```

There is no linter/formatter configured. Leave `OPENAI_TEMPERATURE` empty for models that reject `temperature`.

## Architecture

Strict layering, each layer calls only the one below: `api/` → `llm/` (+ `memory/`) → `tools/` → `services/` → `data/`.

- **`llm/` is the only place that talks to OpenAI.** `llm/models.py:crear_modelo()` builds the `ChatOpenAI`; everything else receives a model so tests can inject a fake (`GenericFakeChatModel` subclass whose `bind_tools` returns `self`, fed a scripted list of `AIMessage`s — see `tests/test_agent_flow.py`).
- **`services/` knows nothing about LangChain**; `tools/eventhub_tools.py` just wraps them with `@tool` and serializes to JSON. Tool selection is done by the model from docstrings — there is no keyword routing, so docstrings are behavior.
- **`api/` has no logic**: validates (Pydantic in `api/schemas.py`), calls `llm/`, maps errors to HTTP (503 without API key, 409 if a thread has a pending confirmation).

Three incremental "steps" of the FastAPI app:
1. `POST /politicas` — LCEL chain (`llm/chain.py`) answering only from `data/policies.md`; no memory.
2. Memory — shared `InMemorySaver` (`memory/checkpointer.py`) keyed by `thread_id`. `memory/middleware.py` trims **only what is sent to the model** to the last 10 messages (excluding the system prompt) via `wrap_model_call` — deliberately not `before_model`, whose return value would be merged into persisted state. `memory/trim.py` advances the cut so no orphan `ToolMessage` is sent.
3. `POST /chat` — `create_agent` in `llm/agent.py` (cached via `lru_cache` in `obtener_agente()`) with trim middleware + `HumanInTheLoopMiddleware` interrupting before `reservar_entradas`. `POST /chat/confirmar` resumes with `Command(resume={"decisions": [{"type": "approve"|"reject"}]})`.

Behavioral invariants enforced by tests:
- `consultar_pedido` returns the **same** generic message for nonexistent order and email mismatch (no info leak).
- `reservar_entradas` writes `events.json` atomically (temp file + `os.replace`).
- Data dir comes from `config.settings.data_dir()`, read on every call so `EVENTHUB_DATA_DIR` can redirect it. Tests use the `datos_temporales` fixture (`tests/conftest.py`) and demos copy `data/` to a temp dir — never mutate real `data/` stock.

### LangGraph versions (`grafos/`)

Four cumulative versions, each a separate module (the repo has a single commit and no git tags):
- v1: `TypedDict` state, rule-based classification, conditional edge, no LLM.
- v2: `MessagesState` + chatbot node with policies prompt.
- v3: `InMemorySaver`, `thread_id`, `get_state` (`config_hilo` reused by v4).
- v4: hand-written tools node (not `ToolNode`), loop `chatbot ↔ herramientas`, `pasos` counter (no reducer, reset per turn) and `MAX_PASOS=5` exiting via a `limite` node. Reuses `buscar_eventos`/`consultar_pedido` from `tools/`.

`grafos/comun.py` holds the shared system prompt (`prompt_sistema(con_herramientas)`) and diagram helpers. Each `construir_grafo(modelo=None, checkpointer=None)` accepts injected model/checkpointer for tests.

### CRAG (`rag/` + `grafos/v5_crag.py`)

See `docs/crag.md`. `rag/` = pgvector schema, ingestion (section-based chunks, metadata `{documento, archivo, tipo, titulo, seccion, chunk, total_chunks}`), `recuperar(pregunta, k)`, baseline `responder_basico`, Tavily `buscar_en_web`, and the 15 `CASOS`. Embeddings live in `llm/embeddings.py` (OpenAI only from `llm/`). Single-tenant: no RLS/`empresa_id`, but the app connects as `rag_app`, never `postgres`.

v5 `construir_grafo(modelo=None, recuperador=None, buscador_web=None, reranking=False)`: every LLM step uses `with_structured_output` (Pydantic: `EvaluacionDocumento`, `ConsultaReescrita`, `PuntuacionDocumento`, `RespuestaCitada`). Routing: internal pass needs ALL docs relevant to skip rewriting; web pass needs ANY; `MAX_INTENTOS=2` rewrites caps the loop; `buscable=false` (ambiguous/off-topic) skips the web. `generar` validates cited ids against the context and returns `RESPUESTA_SIN_INFO_CRAG` without calling the LLM when nothing is relevant. Tests (`tests/test_crag.py`) use a fake whose `with_structured_output` returns a `RunnableLambda`.

### Multimodal agent (`grafos/v6_multimodal.py` + `grafos/investigar.py`, proyecto12)

See `docs/multimodal.md`. Flow: `preparar_entrada → enrutar → {responder | agente⇄herramientas(+limite) | investigar[subgraph]} → sintetizar_voz (only if modalidad=="audio") → END`.
- `preparar_entrada` turns audio (STT, `llm/audio.py`) and images (`llm/vision.py:extraer_datos_imagen` → Pydantic `DatosImagen`, whose `model_validator` normalizes/discards fields into `avisos`) into a text `HumanMessage`, and empties `entrada` so base64 never lands in the checkpoint.
- Multimodal memory = `contexto_multimodal` channel (`operator.add` reducer, items `{id: IMG<n>, turno, descripcion, datos}`) injected into every system prompt (`prompt_v6`), the router and the research planner — that is what survives the 10-message trim. Raw images are deliberately not stored.
- `enrutar` uses `with_structured_output(DecisionRuta{ruta, motivo})`; code overrides: no Tavily → `herramientas`, router error → `herramientas`. `responder` has no tools bound.
- Tools: `buscar_eventos`, `consultar_pedido`, and `tools/conocimiento_tools.py:crear_buscar_informacion(recuperador)` (pgvector; returns JSON error if DB is down). The v4/v6 hand-written tool node lives in `grafos/comun.py` (`ejecutar_tool_calls`, `cerrar_tool_calls_pendientes`).
- `investigar` subgraph: `planificar` (`PlanInvestigacion`, min 3, >5 truncated) → `Send("buscar")` per subquestion (parallel) → `redactar` (`InformeInvestigacion`; `[Fn]` ids validated in code, "Fuentes" built from real search results). Limits `EVENTHUB_MAX_BUSQUEDAS=5`, `EVENTHUB_TIEMPO_MAX_INVESTIGACION=60`. It has `input_schema`/`output_schema` so `contexto_multimodal` (with reducer in the parent) is not re-emitted — keep that when touching it, or the parent duplicates entries.
- `construir_grafo(modelo, checkpointer, buscador_web, recuperador, extractor_imagen, transcriptor, sintetizador, max_busquedas, tiempo_max_s)`: everything injectable; tests use `tests/falsos_v6.py` (`ModeloV6` scripts chat replies and per-schema structured replies by schema class name).
- Diagram needs `xray=True` (`guardar_diagrama(grafo, "v6", xray=True)`) to show the subgraph.
- `observabilidad.py` (root module, adapted from proyecto6): one turn = trace `responder-mensaje-v6`, session = thread_id. STT/TTS/Tavily are logged as manual **generations** with `cost_details` (Tavily too, because Langfuse only sums generation costs); prices in `config/settings.py`. `coste_sesion()` reads `api.observations.get_many(session_id=...)`. `tests/conftest.py` has an autouse fixture that disables Langfuse and redirects `EVENTHUB_AUDIO_DIR`; trace shape is tested with `InMemorySpanExporter`.
- TTS returns WAV (exact duration → cost); `texto_para_voz` strips markdown/URLs/citations and reads only title+summary of research reports.

`data/conocimiento/` deliberately has no public transport, parking, addresses or accessibility info (external/ambiguous questions depend on it); `data/policies.md` stays untouched.

## Sample data worth knowing

- Valencia concerts: EV001, EV002 (cheapest), EV003 (sold out), EV004.
- Test order `EH-1001` / `laura.martinez@example.com`; LangGraph demo order `EH-1003` / `ana.gomez@example.com` (EV013, Madrid, Dec 2026).
- Policies say nothing about parking or accessibility — the assistant must say it doesn't know.

Changing `data/` or the demo outputs usually requires updating `docs/` (`cambios_datos.md`, `entrega_langgraph.md`, `conversacion_prueba.md`) and the README examples.
