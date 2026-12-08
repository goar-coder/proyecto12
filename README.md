# Asistente EventHub (LangChain + FastAPI)

> Documentación completa en [docs/](docs/README.md): arquitectura, funcionamiento, API, datos y pruebas.
>
> **Tutorial del proyecto CRAG** (de cero a la comparativa, con ejemplos del código): [tutorial/](tutorial/README.md).

Asistente de atención al cliente para EventHub, una plataforma de venta de entradas, construido en tres pasos:

1. **Cadena LCEL** que responde sobre las políticas de la empresa (`POST /politicas`).
2. **Memoria** por conversación (`thread_id`) con recorte del historial a 10 mensajes.
3. **Herramientas** que el modelo elige solo (buscar eventos, consultar pedidos y reservar entradas con confirmación humana) (`POST /chat`).

## Puesta en marcha (menos de 5 minutos)

### Opción A — Docker (todo con un comando)

Requisitos: Docker con Compose v2 y las claves en `.env`.

```bash
cp .env.example .env               # OPENAI_API_KEY, TAVILY_API_KEY y LANGFUSE_*
mkdir -p salidas/audio             # carpeta de los audios de respuesta (que no la cree Docker como root)
docker compose up -d --build       # db (pgvector) → ingesta (solo si está vacía) → app (FastAPI)
```

Levanta la base de datos (`rag_pgvector_p12`, puerto 5435), carga la base de conocimiento la primera vez y arranca la API en <http://127.0.0.1:9000> (`eventhub_app_p12`). Servicios, configuración y comandos en [docs/docker.md](docs/docker.md).

### Opción B — En local (para desarrollar)

Requisitos: Python 3.11 o superior y una clave de la API de OpenAI.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # y pon tu OPENAI_API_KEY en .env
                                   # (si tu modelo no admite temperature, vacía OPENAI_TEMPERATURE)
uvicorn main:app --reload --port 9000
```

La API escucha en el **puerto 9000** (por defecto uvicorn usaría el 8000, por eso hay que pasar `--port 9000`). También se puede arrancar con `python main.py`, que usa el puerto 9000 sin indicarlo.

### Página de prueba del chatbot

Con el servidor arrancado, abre **<http://127.0.0.1:9000/>** ([static/index.html](static/index.html)). Es un chat sencillo que llama a la API:

- **Modo «Chat (agente)»** (`POST /chat`): conversación con memoria. El campo `thread_id` identifica la conversación; «Nueva conversación» genera otro para comprobar que la memoria no se comparte. En cada respuesta se muestran las herramientas que ha llamado el agente. Cuando quiere reservar aparecen los botones **Aprobar / Rechazar**, que llaman a `POST /chat/confirmar`.
- **Modo «Solo políticas»** (`POST /politicas`): solo la cadena LCEL del paso 1, sin memoria ni herramientas.
- Los botones de sugerencias reproducen los turnos de la demo de entrega.

Para escribir libremente sin mensajes de ejemplo, abre **<http://127.0.0.1:9000/chat-libre>** ([static/chat_libre.html](static/chat_libre.html)). Es la misma página sin los botones de sugerencias y con su propia conversación (otro `thread_id` guardado en el navegador).

### Endpoints

También puedes probarlos en <http://127.0.0.1:9000/docs>:

| Endpoint | Body | Respuesta |
|---|---|---|
| `GET /health` | – | `{"status": "ok"}` |
| `POST /politicas` | `{"pregunta": "..."}` | `{"respuesta": "..."}` (paso 1, sin memoria) |
| `POST /chat` | `{"thread_id": "t1", "mensaje": "..."}` | `{"respuesta", "herramientas"}` o `{"estado": "pendiente_confirmacion", "accion", "argumentos"}` |
| `POST /chat/confirmar` | `{"thread_id": "t1", "aprobar": true}` | reanuda el agente y devuelve la respuesta |

Si `/chat` devuelve `pendiente_confirmacion`, ese thread no acepta mensajes nuevos (responde 409) hasta que se llama a `/chat/confirmar`.

Demo de entrega (conversación de 9 turnos; genera `docs/conversacion_prueba.md`):

```bash
python scripts/demo_conversacion.py
```

La demo trabaja sobre una copia temporal de `data/`, así que se puede repetir sin cambiar el stock real.

Tests (no llaman a OpenAI):

```bash
pytest
```

## Versión LangGraph (grafos/)

El asistente también está rehecho como grafo de LangGraph, en cuatro versiones que crecen una sobre otra (cada una con su tag de git):

| Versión | Ejecutar | Qué añade |
|---|---|---|
| 1 | `python -m grafos.v1_grafo_simple` | Estado `TypedDict`, clasificación por reglas y arista condicional (sin LLM) |
| 2 | `python -m grafos.v2_chatbot` | `MessagesState` y nodo chatbot con el prompt y las políticas |
| 3 | `python -m grafos.v3_memoria --demo` | Checkpointer `InMemorySaver`, `thread_id` y `get_state` |
| 4 | `python -m grafos.v4_herramientas` | Nodo de herramientas a mano, bucle chatbot ↔ herramientas y límite de pasos |

- Diagramas: `python scripts/generar_diagramas.py` (sin API key). Genera `grafos/diagramas/v1.png` y `v4.png`, más su fuente `.mmd`.
- Prueba de entrega: `python scripts/demo_grafos.py` (genera `docs/entrega_langgraph.md`).

Detalles en [docs/langgraph_pruebas.md](docs/langgraph_pruebas.md), [docs/cambios_codigo.md](docs/cambios_codigo.md) y [docs/cambios_datos.md](docs/cambios_datos.md).

### Pruebas de entrega del ejercicio

Todo lo que pide la entrega está reunido en **[docs/entrega_langgraph.md](docs/entrega_langgraph.md)**. Ese documento lo genera `python scripts/demo_grafos.py`, ejecutando las versiones con el modelo real sobre una copia temporal de `data/`.

| Se pide | Dónde está | Qué muestra |
|---|---|---|
| **Diagrama de la versión 1** | Imagen [grafos/diagramas/v1.png](grafos/diagramas/v1.png) (más abajo) · [entrega § Versión 1](docs/entrega_langgraph.md#versión-1--grafo-simple) · fuente [v1.mmd](grafos/diagramas/v1.mmd) | `START → clasificar`, arista condicional con las ramas `eventos`, `pedido`, `politicas` y `otro` hacia los nodos de respuesta fija, y de ahí a `END` |
| **Diagrama de la versión 4** | Imagen [grafos/diagramas/v4.png](grafos/diagramas/v4.png) (más abajo) · [entrega § Versión 4](docs/entrega_langgraph.md#versión-4--herramientas) · fuente [v4.mmd](grafos/diagramas/v4.mmd) | `START → chatbot`, arista condicional `usar_herramientas` / `limite_alcanzado` / `fin`, bucle `herramientas → chatbot` y `limite → END` |
| **Conversación de la v4 encadenando dos herramientas en una misma respuesta** | [entrega § Conversación A](docs/entrega_langgraph.md#conversación-a-pregunta-del-enunciado-con-email) (y [Conversación B](docs/entrega_langgraph.md#conversación-b-sin-email-el-agente-lo-pide-antes-de-seguir), sin email) | A la pregunta «¿Mi pedido EH-1003 es para un concierto en Madrid? Si es así, dime otros conciertos en Madrid ese mes», el agente llama a `consultar_pedido` → `buscar_eventos` → `buscar_eventos(mes="2026-12")` antes de responder: es Rock en la Gran Vía (11-12-2026), y los otros del mes son Coros de Navidad en el Retiro y Sinfonía de Invierno (agotado) |
| **Salida de `get_state` de un hilo con 4 mensajes o más** | [entrega § get_state hilo-1 (v3)](docs/entrega_langgraph.md#get_state-del-hilo-1) · [entrega § get_state conv-a (v4)](docs/entrega_langgraph.md#get_state-del-hilo-conv-a) | v3: 4 mensajes (`human`, `ai`, `human`, `ai`), `next=()` y `checkpoint_id`. v4: 12 mensajes con los `tool_calls`, los `ToolMessage` y el contador `pasos` |

#### Diagramas (imágenes)

Las imágenes están guardadas en [grafos/diagramas/](grafos/diagramas/), junto a su fuente Mermaid (`.mmd`).

**Versión 1 — grafo simple** ([v1.png](grafos/diagramas/v1.png) · [v1.mmd](grafos/diagramas/v1.mmd))

![Diagrama de la versión 1](grafos/diagramas/v1.png)

**Versión 4 — herramientas** ([v4.png](grafos/diagramas/v4.png) · [v4.mmd](grafos/diagramas/v4.mmd))

![Diagrama de la versión 4](grafos/diagramas/v4.png)

Las líneas discontinuas son aristas condicionales y las continuas, aristas fijas. En la v4 se ve el bucle `herramientas → chatbot` y la salida por `limite` cuando se alcanza `MAX_PASOS`.

Cómo regenerar cada prueba por separado:

```bash
python scripts/generar_diagramas.py      # diagramas v1 y v4: .mmd (sin red) y .png (usa mermaid.ink, necesita internet)
python scripts/demo_grafos.py            # documento de entrega completo (necesita OPENAI_API_KEY)
python -m grafos.v3_memoria --demo       # hilos aislados + get_state en la terminal
python -m grafos.v4_herramientas         # conversación interactiva; /historial muestra get_state
```

Los mismos requisitos también se comprueban sin OpenAI en [tests/test_grafos.py](tests/test_grafos.py):
- los diagramas: `test_v1_diagrama_tiene_arista_condicional` y `test_v4_diagrama`;
- el encadenamiento de herramientas: `test_v4_encadena_dos_herramientas_en_una_respuesta`;
- el `get_state` con 4 mensajes: `test_v3_hilos_aislados_y_get_state`.

## Corrective RAG con pgvector (proyecto11)

Base de conocimiento de 9 documentos (políticas, preguntas frecuentes, 3 recintos y 2 festivales) en PostgreSQL + pgvector, un RAG básico de referencia y un grafo **CRAG** escrito a mano en LangGraph ([grafos/v5_crag.py](grafos/v5_crag.py)). El grafo evalúa los fragmentos con salida estructurada y, si no sirven, reescribe la consulta y busca en la web con Tavily. Cita cada dato distinguiendo documento interno y URL, y tiene un límite de reintentos.

```bash
docker compose up -d db                    # solo PostgreSQL + pgvector (contenedor rag_pgvector_p12) en el puerto 5435
python -m rag.ingesta                      # ingesta data/conocimiento/ (necesita OPENAI_API_KEY)
python -m rag.basico "¿Qué objetos están prohibidos en el WiZink Center?"
python -m grafos.v5_crag "¿Cómo llego en metro al WiZink Center?"   # necesita TAVILY_API_KEY
python scripts/comparativa_crag.py         # 15 preguntas: básico vs CRAG → docs/entrega_crag.md
```

Los tres entregables (diagrama, tabla de las 15 preguntas y traza) están en [entrega/](entrega/README.md). Explicación completa en [docs/crag.md](docs/crag.md) y prueba de entrega (diagrama, tabla, traza y reranking) en [docs/entrega_crag.md](docs/entrega_crag.md).

## Agente multimodal con investigación (proyecto12)

Un único grafo de LangGraph con memoria ([grafos/v6_multimodal.py](grafos/v6_multimodal.py)) que:
- **lee imágenes** (foto de una entrada o de un cartel) con un modelo con visión y las convierte en una estructura validada (`DatosImagen`: evento, fecha, hora, recinto, número de pedido…);
- **entiende notas de voz** (STT) y, si el cliente habla por voz, **responde también en audio** (TTS);
- **investiga por su cuenta** con el subgrafo `investigar`: de 3 a 5 subpreguntas, búsquedas web en paralelo, informe con fuentes reales y límites de búsquedas y de tiempo;
- decide la ruta (**chat**, **herramientas** o **investigar**) en el nodo `enrutar` y la **justifica** en cada turno;
- recuerda las imágenes entre turnos (una entrada del turno 1 sirve en el turno 3) y mide el **coste por conversación con Langfuse**.

![Diagrama v6](grafos/diagramas/v6.png)

```bash
python scripts/generar_muestras.py         # muestras/: foto de entrada, cartel y nota de voz
uvicorn main:app --reload --port 9000      # → /multimodal-chat (con ejemplos) o /multimodal-libre (chat abierto + guion)
python -m grafos.v6_multimodal             # terminal: /imagen <ruta> [texto], /audio <ruta>
python scripts/demo_multimodal.py          # prueba de entrega → docs/entrega_multimodal.md
python scripts/coste_conversacion.py <thread_id>   # coste de una conversación en Langfuse
```

Necesita `OPENAI_API_KEY`, `TAVILY_API_KEY`, las claves `LANGFUSE_*` y la base de conocimiento del proyecto11 (con Docker, `docker compose up -d --build` lo deja todo listo: ver [docs/docker.md](docs/docker.md)). Diseño y decisiones en [docs/multimodal.md](docs/multimodal.md). La prueba de entrega (foto de entrada y pregunta de seguimiento, nota de voz con respuesta en audio, informe de investigación con fuentes, diagrama y coste) está en [docs/entrega_multimodal.md](docs/entrega_multimodal.md), y los archivos en [entrega/proyecto12/](entrega/proyecto12/).

## Cómo funciona

### Paso 1 — Cadena LCEL ([llm/chain.py](llm/chain.py))
`ChatPromptTemplate | ChatOpenAI | StrOutputParser`. El mensaje de sistema incluye el texto de `data/policies.md` y obliga a responder solo con esas políticas. Si la respuesta no está ahí, el modelo dice que no tiene la información y remite a soporte. No guarda memoria.

### Paso 2 — Memoria ([memory/](memory/))
- `InMemorySaver` guarda el historial de cada conversación con su `thread_id`. Las conversaciones no se comparten y se pierden al reiniciar el proceso.
- Un middleware `wrap_model_call` recorta **solo lo que se envía al modelo** a los últimos 10 mensajes, sin contar el prompt de sistema. El historial completo sigue en el checkpointer. Se usa `wrap_model_call` y no `before_model` porque lo que devuelve `before_model` se fusiona con el estado guardado.
- Si el corte deja un `ToolMessage` al principio sin su `AIMessage` con `tool_calls`, el corte se adelanta para no enviar mensajes de herramienta huérfanos. Nunca se envían más de 10.

### Paso 3 — Herramientas y agente ([tools/](tools/), [llm/agent.py](llm/agent.py))
- `buscar_eventos(ciudad, categoria)`: filtra sin distinguir mayúsculas ni tildes.
- `consultar_pedido(id_pedido, email)`: solo devuelve el estado si el email coincide. Si el pedido no existe o el email no coincide, devuelve el **mismo** mensaje genérico.
- `reservar_entradas(id_evento, cantidad)`: valida los datos, descuenta el stock y guarda `events.json` de forma atómica (escribe un fichero temporal y lo reemplaza con `os.replace`).
- `create_agent` con el prompt de sistema (políticas y reglas de no inventar), el checkpointer y dos middlewares: el recorte y `HumanInTheLoopMiddleware`, que interrumpe antes de `reservar_entradas`. `/chat/confirmar` reanuda con `Command(resume={"decisions": [{"type": "approve" | "reject"}]})`.
- No hay enrutado por palabras clave: el modelo decide qué herramienta usar a partir de sus docstrings.

## Estructura

```
api/        endpoints FastAPI y esquemas Pydantic
services/   lógica de negocio: eventos, pedidos, reservas y E/S de JSON
tools/      herramientas @tool (finas, llaman a services/ o a rag/)
llm/        único sitio que habla con OpenAI: modelo, cadena LCEL, agente, prompts, embeddings, visión y audio
rag/        base de conocimiento pgvector: esquema, ingesta, recuperación, RAG básico, Tavily y las 15 preguntas
memory/     checkpointer, recorte del historial y su middleware
config/     lectura de OPENAI_API_KEY, OPENAI_MODEL y EVENTHUB_DATA_DIR desde .env
data/       events.json, orders.json, policies.md y conocimiento/ (9 documentos del CRAG)
scripts/    demo_conversacion.py (sesión 4), demo_grafos.py, generar_diagramas.py (LangGraph), comparativa_crag.py,
            generar_muestras.py, demo_multimodal.py y coste_conversacion.py (proyecto12)
static/     index.html (GET /) y multimodal.html (GET /multimodal-chat): páginas de prueba
muestras/   imágenes y nota de voz sintéticas de la demo multimodal
observabilidad.py  trazas y coste con Langfuse (agente v6)
grafos/     versiones LangGraph v1–v4, v5 (CRAG), v6 (multimodal + subgrafo investigar) y diagramas Mermaid
tests/      pytest (servicios, recorte, flujo del agente con modelo falso, API, grafos)
docs/       conversacion_prueba.md (salida de la demo)
main.py     crea la app FastAPI
```

## Datos de ejemplo útiles

- Conciertos en Valencia: `EV001` (35 €), `EV002` (22,50 €, el más barato), `EV003` (agotado) y `EV004` (45 €).
- Pedido de prueba: `EH-1001` con el email `laura.martinez@example.com`.
- Pedido de la demo LangGraph: `EH-1003` (`ana.gomez@example.com`), concierto en Madrid en diciembre de 2026 (EV013); otros conciertos en Madrid ese mes: EV014 y EV015 (agotado).
- Las políticas no dicen nada de parking ni de accesibilidad, así que el asistente debe responder que no tiene esa información.
