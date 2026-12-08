# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

EventHub customer-support assistant (ticketing platform) built with LangChain + FastAPI, plus a parallel LangGraph re-implementation in `grafos/`. Code, identifiers, comments, docs and commit messages are in **Spanish** — keep that convention. Full docs live in `docs/` (arquitectura, funcionamiento, api, datos, pruebas, tutorials).

## Commands

```bash
source .venv/bin/activate
pip install -r requirements.txt          # pinned versions
cp .env.example .env                     # needs OPENAI_API_KEY; OPENAI_MODEL defaults to gpt-4.1-mini

uvicorn main:app --reload --port 9000    # or: python main.py  (port 9000, not 8000)
pytest                                   # no test calls OpenAI
pytest tests/test_grafos.py::test_v4_diagrama   # single test

python scripts/demo_conversacion.py      # 9-turn demo → docs/conversacion_prueba.md (needs API key)
python scripts/demo_grafos.py            # LangGraph delivery demo → docs/entrega_langgraph.md (needs API key)
python scripts/generar_diagramas.py      # grafos/diagramas/v1,v4 .mmd (offline) + .png (uses mermaid.ink, needs internet)
python -m grafos.v1_grafo_simple | v2_chatbot | v3_memoria --demo | v4_herramientas

# Proyecto11 (CRAG): needs Docker, OPENAI_API_KEY and TAVILY_API_KEY
docker compose up -d                     # PostgreSQL + pgvector on host port 5435 (rag/schema.sql on empty volume)
python -m rag.ingesta                    # data/conocimiento/*.md → 51 fragments (idempotent)
python -m rag.basico "pregunta"          # baseline RAG (top-4)
python -m grafos.v5_crag [--reranking] "pregunta"   # prints trace + answer with sources
python scripts/comparativa_crag.py       # 15 questions × 3 systems + LLM judge → docs/entrega_crag.md + entrega/ (~75 s)
python scripts/comparativa_crag.py --solo-informe   # rebuild report from docs/resultados_crag.json, no API calls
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

Four cumulative versions, each with a git tag (`v1-grafo-simple`, `v2-chatbot`, `v3-memoria`, `v4-herramientas`):
- v1: `TypedDict` state, rule-based classification, conditional edge, no LLM.
- v2: `MessagesState` + chatbot node with policies prompt.
- v3: `InMemorySaver`, `thread_id`, `get_state` (`config_hilo` reused by v4).
- v4: hand-written tools node (not `ToolNode`), loop `chatbot ↔ herramientas`, `pasos` counter (no reducer, reset per turn) and `MAX_PASOS=5` exiting via a `limite` node. Reuses `buscar_eventos`/`consultar_pedido` from `tools/`.

`grafos/comun.py` holds the shared system prompt (`prompt_sistema(con_herramientas)`) and diagram helpers. Each `construir_grafo(modelo=None, checkpointer=None)` accepts injected model/checkpointer for tests.

### CRAG (`rag/` + `grafos/v5_crag.py`)

See `docs/crag.md`. `rag/` = pgvector schema, ingestion (section-based chunks, metadata `{documento, archivo, tipo, titulo, seccion, chunk, total_chunks}`), `recuperar(pregunta, k)`, baseline `responder_basico`, Tavily `buscar_en_web`, and the 15 `CASOS`. Embeddings live in `llm/embeddings.py` (OpenAI only from `llm/`). Single-tenant: no RLS/`empresa_id`, but the app connects as `rag_app`, never `postgres`.

v5 `construir_grafo(modelo=None, recuperador=None, buscador_web=None, reranking=False)`: every LLM step uses `with_structured_output` (Pydantic: `EvaluacionDocumento`, `ConsultaReescrita`, `PuntuacionDocumento`, `RespuestaCitada`). Routing: internal pass needs ALL docs relevant to skip rewriting; web pass needs ANY; `MAX_INTENTOS=2` rewrites caps the loop; `buscable=false` (ambiguous/off-topic) skips the web. `generar` validates cited ids against the context and returns `RESPUESTA_SIN_INFO_CRAG` without calling the LLM when nothing is relevant. Tests (`tests/test_crag.py`) use a fake whose `with_structured_output` returns a `RunnableLambda`.

`data/conocimiento/` deliberately has no public transport, parking, addresses or accessibility info (external/ambiguous questions depend on it); `data/policies.md` stays untouched.

## Sample data worth knowing

- Valencia concerts: EV001, EV002 (cheapest), EV003 (sold out), EV004.
- Test order `EH-1001` / `laura.martinez@example.com`; LangGraph demo order `EH-1003` / `ana.gomez@example.com` (EV013, Madrid, Dec 2026).
- Policies say nothing about parking or accessibility — the assistant must say it doesn't know.

Changing `data/` or the demo outputs usually requires updating `docs/` (`cambios_datos.md`, `entrega_langgraph.md`, `conversacion_prueba.md`) and the README examples.
