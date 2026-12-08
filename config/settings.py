"""Configuración de la aplicación leída del entorno / fichero .env."""

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent

# Carga .env (si existe) sin pisar variables ya definidas en el entorno.
load_dotenv(RAIZ_PROYECTO / ".env")

MODELO_POR_DEFECTO = "gpt-4.1-mini"


def openai_api_key() -> str | None:
    return os.getenv("OPENAI_API_KEY")


def openai_model() -> str:
    return os.getenv("OPENAI_MODEL") or MODELO_POR_DEFECTO


def data_dir() -> Path:
    """Carpeta de datos. Se lee en cada llamada para que tests y demo puedan
    apuntar a una copia temporal con EVENTHUB_DATA_DIR."""
    return Path(os.getenv("EVENTHUB_DATA_DIR") or RAIZ_PROYECTO / "data")


def openai_temperature() -> float | None:
    """Temperatura del modelo, o None para no enviarla (modelos que no la admiten)."""
    valor = os.getenv("OPENAI_TEMPERATURE", "").strip()
    return float(valor) if valor else None


# --- Proyecto11: base de conocimiento (pgvector) y CRAG -------------------------

URL_BD_POR_DEFECTO = "postgresql://rag_app:rag_app_pass@localhost:5435/rag"
MODELO_EMBEDDING_POR_DEFECTO = "text-embedding-3-small"


def database_url() -> str:
    """Conexión a PostgreSQL + pgvector. Debe usar el rol rag_app, nunca postgres."""
    return os.getenv("DATABASE_URL") or URL_BD_POR_DEFECTO


def modelo_embedding() -> str:
    return os.getenv("OPENAI_EMBEDDING_MODEL") or MODELO_EMBEDDING_POR_DEFECTO


def tavily_api_key() -> str | None:
    return os.getenv("TAVILY_API_KEY")


def modelo_juez() -> str:
    """Modelo del juez de la comparativa: por defecto uno más capaz que el del asistente."""
    return os.getenv("OPENAI_MODEL_JUEZ") or "gpt-4.1"


def conocimiento_dir() -> Path:
    """Documentos de la base de conocimiento que se ingestan en pgvector."""
    return data_dir() / "conocimiento"


# --- Proyecto12: multimodal, investigación y observabilidad ---------------------

def _float_env(nombre: str, defecto: float) -> float:
    valor = os.getenv(nombre, "").strip()
    return float(valor) if valor else defecto


def modelo_stt() -> str:
    """Modelo de transcripción (speech to text)."""
    return os.getenv("OPENAI_STT_MODEL") or "gpt-4o-mini-transcribe"


def modelo_tts() -> str:
    """Modelo de síntesis de voz (text to speech)."""
    return os.getenv("OPENAI_TTS_MODEL") or "gpt-4o-mini-tts"


def voz_tts() -> str:
    return os.getenv("OPENAI_TTS_VOICE") or "nova"


def max_busquedas() -> int:
    """Límite de búsquedas web por investigación (una por subpregunta)."""
    return int(_float_env("EVENTHUB_MAX_BUSQUEDAS", 5))


def tiempo_max_investigacion() -> float:
    """Segundos máximos para las búsquedas de una investigación."""
    return _float_env("EVENTHUB_TIEMPO_MAX_INVESTIGACION", 60.0)


def carpeta_audio() -> Path:
    """Dónde se guardan los mp3/wav de las respuestas por voz."""
    return Path(os.getenv("EVENTHUB_AUDIO_DIR") or RAIZ_PROYECTO / "salidas" / "audio")


# Precios en USD (OpenAI y Tavily, diciembre de 2026). Los de los modelos de chat los
# conoce Langfuse; estos se envían a mano como cost_details porque las llamadas de audio y
# Tavily no pasan por LangChain. Se pueden cambiar por entorno si cambian las tarifas.
def precio_stt_audio_1m() -> float:
    """USD por millón de tokens de audio de entrada (gpt-4o-mini-transcribe)."""
    return _float_env("PRECIO_STT_AUDIO_1M", 3.0)


def precio_stt_texto_entrada_1m() -> float:
    return _float_env("PRECIO_STT_TEXTO_ENTRADA_1M", 1.25)


def precio_stt_texto_salida_1m() -> float:
    return _float_env("PRECIO_STT_TEXTO_SALIDA_1M", 5.0)


def precio_tts_minuto() -> float:
    """USD por minuto de audio generado (estimación oficial de gpt-4o-mini-tts)."""
    return _float_env("PRECIO_TTS_MINUTO", 0.015)


def precio_busqueda_web() -> float:
    """USD por búsqueda básica de Tavily (1 crédito, plan de pago por uso)."""
    return _float_env("PRECIO_BUSQUEDA_WEB", 0.008)


# --- Langfuse (como en proyecto6) -------------------------------------------------

def langfuse_tracing() -> bool:
    """Trazas activas si hay claves y EVENTHUB_LANGFUSE_TRACING no es 0."""
    if os.getenv("EVENTHUB_LANGFUSE_TRACING", "1").strip() == "0":
        return False
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))


def langfuse_mask_pii() -> bool:
    return os.getenv("EVENTHUB_LANGFUSE_MASK_PII", "1").strip() != "0"


def usuario_por_defecto() -> str:
    return os.getenv("EVENTHUB_USUARIO") or "anonimo"
