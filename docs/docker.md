# Ejecutar EventHub con Docker

Todo el proyecto se levanta con un solo comando: la base de datos (PostgreSQL + pgvector), la carga de la base de conocimiento y la API FastAPI con sus páginas web.

```bash
cp .env.example .env            # pon OPENAI_API_KEY, TAVILY_API_KEY y las claves LANGFUSE_*
docker compose up -d --build    # construye la imagen y arranca todo
```

Abre después:

| URL | Qué es |
|---|---|
| <http://127.0.0.1:9000/multimodal-libre> | Agente multimodal en chat abierto, con el guion de la demo al lado |
| <http://127.0.0.1:9000/multimodal-chat> | Agente multimodal con botones de ejemplo |
| <http://127.0.0.1:9000/> · <http://127.0.0.1:9000/chat-libre> | Chat del agente de la sesión 4 (con y sin ejemplos) |
| <http://127.0.0.1:9000/docs> | Swagger UI de la API |

## Servicios

Los define [docker-compose.yml](../docker-compose.yml):

| Servicio | Contenedor | Qué hace |
|---|---|---|
| `db` | `rag_pgvector_p12` | PostgreSQL 16 + pgvector. Puerto **5435** en el host. Volumen `proyecto12_pgdata_p12`. La primera vez (volumen vacío) ejecuta [rag/schema.sql](../rag/schema.sql): tabla `fragmentos`, índice HNSW, función de búsqueda y rol `rag_app` |
| `ingesta` | `eventhub_ingesta_p12` | Servicio de un solo uso: `python -m rag.ingesta --si-vacia`. Si la tabla está vacía, carga los 9 documentos de `data/conocimiento/` (51 fragmentos, con embeddings de OpenAI). Si ya hay datos, no hace nada y no gasta nada. Termina con `Exited (0)`: es lo normal |
| `app` | `eventhub_app_p12` | La API FastAPI (`uvicorn main:app`) en el puerto **9000**. Arranca cuando `db` está sana y `ingesta` ha terminado bien. Tiene healthcheck sobre `/health` y `restart: unless-stopped` |

```
docker compose up -d --build
   db ──(healthy)──► ingesta ──(terminada OK)──► app  →  http://127.0.0.1:9000
```

`app` e `ingesta` usan la misma imagen, `eventhub-p12:latest`, que construye el [Dockerfile](../Dockerfile):
- base `python:3.12-slim`;
- instala `requirements.txt` en una capa aparte, que se reutiliza mientras no cambien las dependencias;
- copia el código;
- se ejecuta con un usuario sin privilegios (`eventhub`, uid 1000).

[.dockerignore](../.dockerignore) deja fuera `.venv/`, `.env`, `.git/`, `salidas/`, `entrega/` y las cachés. Las claves **nunca** entran en la imagen.

## Configuración

- **Claves**: `app` e `ingesta` leen `.env` con `env_file`. Si no existe `.env`, arrancan igual, pero las rutas que llaman a OpenAI devuelven 503.
- **Base de datos**: dentro de Docker la app se conecta a `db:5432` por la red interna de compose. El compose fija `DATABASE_URL=postgresql://rag_app:rag_app_pass@db:5432/rag`, que tiene prioridad sobre el valor de `.env` (`localhost:5435`, que es el que usa el código cuando se ejecuta fuera de Docker). La app usa siempre el rol `rag_app`, nunca `postgres`.
- **Audios de respuesta**: el volumen `./salidas:/app/salidas` hace que los `.wav` del TTS aparezcan en `salidas/audio/` del proyecto. Si Docker crea esa carpeta, será de root y el contenedor no podrá escribir en ella. Créala antes con `mkdir -p salidas/audio` (con un uid distinto de 1000, ajusta los permisos).
- **Langfuse**: con las claves en `.env`, la app en Docker envía las trazas igual que en local. El botón «Coste de la conversación» y `GET /multimodal/coste/{thread_id}` funcionan.
- **Datos de eventos y pedidos**: `data/` va dentro de la imagen. Las reservas de `/chat` modifican la copia del contenedor, no el `data/events.json` del repositorio. Al reconstruir la imagen o recrear el contenedor se vuelve al stock original.
- **Memoria de las conversaciones**: es `InMemorySaver`, así que se pierde al reiniciar el contenedor `app`.

## Comandos útiles

```bash
docker compose up -d --build           # arrancar (o reconstruir tras cambiar el código)
docker compose ps -a                   # estado: db y app «healthy», ingesta «Exited (0)»
docker compose logs -f app             # logs de la API
docker compose logs ingesta            # qué hizo la ingesta en el último arranque
docker compose restart app             # reiniciar solo la API (se pierde la memoria de los chats)
docker compose stop                    # parar todo (los datos de pgvector se conservan)
docker compose down                    # parar y borrar los contenedores (el volumen se conserva)
docker compose down -v                 # … y también el volumen: la próxima vez se reingesta todo

docker compose up -d db                # solo la base de datos, para desarrollar en local con uvicorn
docker compose run --rm ingesta python -m rag.ingesta   # forzar la reingesta completa
docker compose exec -T db psql -U postgres -d rag < rag/schema.sql   # reaplicar el esquema
```

**Cambios en el código.** La imagen no monta el código: después de cambiar algo, ejecuta `docker compose up -d --build`. Para desarrollar con recarga automática es más cómodo levantar solo la base de datos y ejecutar la API en local:

```bash
docker compose up -d db
.venv/bin/python -m uvicorn main:app --reload --port 9000
```

Los scripts (`demo_multimodal.py`, `comparativa_crag.py`, `coste_conversacion.py`…) y los tests se siguen ejecutando en local con `.venv/bin/python`. Se conectan a pgvector por `localhost:5435`.

## Conflictos de puertos

- **9000**: si ya tienes un `uvicorn` local en el 9000, páralo antes de levantar `app`, o el arranque falla con «port is already allocated».
- **5435**: `rag_pgvector_p11` (proyecto11) usa el mismo puerto. No pueden estar levantados a la vez: `docker stop rag_pgvector_p11` antes de `docker compose up`.
- 5433 y 5434 son de los contenedores de los proyectos 9 y 10.
