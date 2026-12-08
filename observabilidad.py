"""Trazas y coste con Langfuse (adaptado de la sesión 6 / proyecto6).

Estructura (un turno = una traza, una conversación = una sesión con session_id = thread_id):

    responder-mensaje-v6  (agent)     input = lo que envió el usuario, output = respuesta
    ├── transcribir-audio (generation) ← STT, coste enviado a mano (cost_details)
    └── grafo-eventhub-v6             ← CallbackHandler de LangChain: nodos del grafo y
        ├── preparar_entrada             cada llamada al modelo como `generation` (Langfuse
        │   └── ChatOpenAI (visión)      calcula el coste de los modelos de chat por tokens)
        ├── enrutar
        ├── investigar
        │   └── buscar
        │       └── busqueda-web (generation, modelo tavily-search) ← coste enviado a mano
        └── sintetizar_voz
            └── sintetizar-voz (generation) ← TTS, coste enviado a mano

Las llamadas de audio (SDK de openai) y las búsquedas de Tavily no pasan por LangChain:
por eso se registran con `generacion_manual()` y `registrar_busqueda()`, con el coste
calculado con los precios de config/settings.py. Así el coste de la sesión en Langfuse
incluye LLM + visión + STT + TTS + web.

Sin claves de Langfuse, o con EVENTHUB_LANGFUSE_TRACING=0, todo esto no hace nada.
Los emails se enmascaran antes de exportar («a***@example.com»).
"""

import os
import re
from contextlib import contextmanager
from functools import lru_cache
from typing import Iterator, Optional

from config import settings

NOMBRE_TRAZA = "responder-mensaje-v6"  # estable: filtros y scripts de coste lo usan
TAGS_BASE = ["eventhub-v6", "proyecto12"]

_EMAIL = re.compile(r"\b([A-Za-z0-9])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")


def enmascarar_emails(texto: str) -> str:
    """'ana.gomez@example.com' → 'a***@example.com' (se conserva el dominio para depurar)."""
    return _EMAIL.sub(r"\1***@\2", texto)


def _mask_otel_spans(*, params):
    """Hook de exportación de Langfuse: enmascara emails en todos los atributos de texto."""
    from langfuse.types import MaskOtelSpansResult, OtelSpanPatch

    parches = {}
    for identificador, span in params.spans.items():
        cambios = {}
        for clave, valor in span.attributes.items():
            if isinstance(valor, str):
                enmascarado = enmascarar_emails(valor)
                if enmascarado != valor:
                    cambios[clave] = enmascarado
        if cambios:
            parches[identificador] = OtelSpanPatch(set_attributes=cambios)
    return MaskOtelSpansResult(span_patches=parches)


@lru_cache(maxsize=1)
def cliente_langfuse():
    """Cliente único de Langfuse (lo reutilizan el CallbackHandler y las observaciones manuales).

    Lee LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY / LANGFUSE_BASE_URL del entorno."""
    from langfuse import Langfuse

    os.environ.setdefault("LANGFUSE_TRACING_ENVIRONMENT", "development")
    return Langfuse(mask_otel_spans=_mask_otel_spans if settings.langfuse_mask_pii() else None)


def handler_langfuse():
    """CallbackHandler de Langfuse, o None si el trazado está desactivado."""
    if not settings.langfuse_tracing():
        return None
    cliente_langfuse()  # inicializa el cliente con la máscara antes que el handler
    from langfuse.langchain import CallbackHandler

    # public_key explícita: con varios clientes en el proceso, un handler sin ella
    # deja de trazar en silencio.
    return CallbackHandler(public_key=os.environ["LANGFUSE_PUBLIC_KEY"])


def etiquetas(tags: list[str] | None) -> list[str]:
    return sorted(set(TAGS_BASE + (tags or [])))


def config_langchain(thread_id: str, usuario: str | None = None, tags: list[str] | None = None,
                     metadata: dict | None = None) -> dict:
    """Config de invocación del grafo: thread_id para el checkpointer y callbacks de Langfuse."""
    config = {
        "configurable": {"thread_id": thread_id},
        "run_name": "grafo-eventhub-v6",
        "tags": etiquetas(tags),
        "metadata": {"thread_id": thread_id, "user_id": usuario or settings.usuario_por_defecto(),
                     **(metadata or {})},
    }
    handler = handler_langfuse()
    if handler is not None:
        config["callbacks"] = [handler]
    return config


@contextmanager
def traza_turno(thread_id: str, entrada: str, usuario: str | None = None, tags: list[str] | None = None,
                metadata: dict | None = None) -> Iterator[Optional[object]]:
    """Observación raíz de un turno. Devuelve la observación (para `update(output=...)`)
    o None si Langfuse está desactivado."""
    if not settings.langfuse_tracing():
        yield None
        return

    from langfuse import propagate_attributes

    lf = cliente_langfuse()
    # propagate_attributes envuelve la raíz: todas las observaciones (también las generations
    # con coste) llevan session_id, user_id, tags y metadata → coste por sesión.
    with propagate_attributes(
        trace_name=NOMBRE_TRAZA,
        session_id=thread_id,
        user_id=usuario or settings.usuario_por_defecto(),
        tags=etiquetas(tags),
        metadata={k: str(v) for k, v in (metadata or {}).items()},
    ):
        with lf.start_as_current_observation(as_type="agent", name=NOMBRE_TRAZA, input=entrada) as raiz:
            try:
                yield raiz
            except Exception as e:
                raiz.update(level="ERROR", status_message=f"{type(e).__name__}: {e}"[:500])
                raise


def generacion_manual(nombre: str, modelo: str, entrada, salida, usage: dict[str, int],
                      coste: dict[str, float], metadata: dict | None = None) -> None:
    """Registra una llamada a un modelo que no pasa por LangChain (STT, TTS) con su coste."""
    if not settings.langfuse_tracing():
        return
    with cliente_langfuse().start_as_current_observation(
        as_type="generation", name=nombre, model=modelo, input=entrada, output=salida,
        usage_details=usage, cost_details=coste, metadata=metadata,
    ):
        pass


def registrar_busqueda(consulta: str, n_resultados: int, coste: float, error: str | None = None) -> None:
    """Registra una búsqueda web de Tavily con su coste.

    Se registra como `generation` (modelo «tavily-search») y no como `tool` porque Langfuse
    solo suma al coste de la traza y de la sesión el de las observaciones de tipo
    generation/embedding: así la web cuenta en el coste por conversación."""
    if not settings.langfuse_tracing():
        return
    with cliente_langfuse().start_as_current_observation(
        as_type="generation", name="busqueda-web", model="tavily-search", input=consulta,
        output={"resultados": n_resultados, "error": error},
        usage_details={"busquedas": 1}, cost_details={"total": coste},
        metadata={"proveedor": "tavily", "tipo": "herramienta-web"},
        level="ERROR" if error else None,
    ):
        pass


def flush() -> None:
    """Envía las trazas pendientes (llamar antes de que termine un proceso corto)."""
    if settings.langfuse_tracing():
        cliente_langfuse().flush()


# --- Coste por conversación (lectura desde Langfuse) ----------------------------------

CATEGORIAS_COSTE = ("llm", "stt", "tts", "web")


def _categoria(obs_lf) -> str | None:
    """llm (chat, enrutador, visión, investigación), stt, tts o web; None si no es una generation."""
    if (obs_lf.type or "").upper() != "GENERATION":
        return None
    if obs_lf.name == "transcribir-audio":
        return "stt"
    if obs_lf.name == "sintetizar-voz":
        return "tts"
    if obs_lf.name == "busqueda-web" or obs_lf.model == "tavily-search":
        return "web"
    return "llm"


def _observaciones_sesion(lf, session_id: str) -> list:
    """Todas las observaciones de la sesión (endpoint en tiempo real, paginado por cursor)."""
    datos, cursor = [], None
    while True:
        pagina = lf.api.observations.get_many(session_id=session_id, fields="basic,model,usage,metadata",
                                              limit=100, cursor=cursor)
        datos.extend(pagina.data)
        cursor = getattr(pagina.meta, "cursor", None)
        if not cursor or not pagina.data:
            return datos


def coste_sesion(session_id: str, turnos_esperados: int | None = None, espera_max: float = 60.0) -> dict:
    """Coste de una conversación (sesión de Langfuse = thread_id), por turno y por tipo.

    Langfuse calcula el coste de los modelos de chat con sus tablas de precios y suma el de las
    generations manuales (STT, TTS, Tavily). Las trazas tardan unos segundos en ingerirse: se
    reintenta hasta ver `turnos_esperados` trazas completas o hasta `espera_max` segundos."""
    import time

    if not settings.langfuse_tracing():
        raise RuntimeError("Langfuse no está configurado (faltan LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY).")
    lf = cliente_langfuse()
    lf.flush()
    limite = time.monotonic() + espera_max
    while True:
        observaciones = _observaciones_sesion(lf, session_id)
        raices = [o for o in observaciones if o.name == NOMBRE_TRAZA and o.end_time]
        sin_coste = [o for o in observaciones if _categoria(o) and o.total_cost is None]
        listo = (len(raices) >= (turnos_esperados or 1)) and not sin_coste
        if listo or time.monotonic() >= limite:
            break
        time.sleep(3)

    turnos: dict[str, dict] = {}
    for raiz in sorted(raices, key=lambda o: o.start_time):
        meta = raiz.metadata if isinstance(raiz.metadata, dict) else {}
        turnos[raiz.trace_id] = {"trace_id": raiz.trace_id, "inicio": raiz.start_time.isoformat(),
                                 "modalidad": str(meta.get("modalidad", "")).strip('"'),
                                 "ruta": str(meta.get("ruta", "")).strip('"'),
                                 **{c: 0.0 for c in CATEGORIAS_COSTE}, "total": 0.0}
    for o in observaciones:
        categoria = _categoria(o)
        if categoria and o.trace_id in turnos:
            turnos[o.trace_id][categoria] += o.total_cost or 0.0
    for t in turnos.values():
        t["total"] = sum(t[c] for c in CATEGORIAS_COSTE)

    total = {c: sum(t[c] for t in turnos.values()) for c in (*CATEGORIAS_COSTE, "total")}
    proyecto = next((o.project_id for o in observaciones), None)
    base = os.getenv("LANGFUSE_BASE_URL") or os.getenv("LANGFUSE_HOST") or "https://cloud.langfuse.com"
    return {
        "session_id": session_id,
        "turnos": list(turnos.values()),
        "total": total,
        "completo": len(raices) >= (turnos_esperados or 1) and not sin_coste,
        "url": f"{base.rstrip('/')}/project/{proyecto}/sessions/{session_id}" if proyecto else None,
    }


def tabla_coste_markdown(informe: dict) -> str:
    """Tabla markdown con el coste de una conversación (para la demo y el informe de entrega)."""
    filas = ["| Turno | Modalidad | Ruta | LLM | STT | TTS | Web | Total |", "|---|---|---|---|---|---|---|---|"]
    for i, t in enumerate(informe["turnos"], 1):
        filas.append(f"| {i} | {t['modalidad']} | {t['ruta']} | "
                     + " | ".join(f"${t[c]:.5f}" for c in (*CATEGORIAS_COSTE, "total")) + " |")
    tot = informe["total"]
    filas.append("| **Total** | | | " + " | ".join(f"**${tot[c]:.5f}**" for c in (*CATEGORIAS_COSTE, "total")) + " |")
    if informe.get("url"):
        filas.append(f"\nSesión en Langfuse: {informe['url']}")
    if not informe.get("completo", True):
        filas.append("\n_Aviso: Langfuse aún no había ingerido todas las trazas; el total puede ser parcial._")
    return "\n".join(filas)
