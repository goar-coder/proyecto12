"""Endpoints HTTP. Solo traducen HTTP ↔ funciones de llm/ y grafos/ (agente v6)."""

import base64
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from api.schemas import (
    Confirmacion,
    MensajeChat,
    MensajeMultimodal,
    PreguntaPolitica,
    RespuestaChat,
    RespuestaMultimodal,
    RespuestaPendiente,
    RespuestaTexto,
)
import observabilidad
from config.settings import openai_api_key
from grafos import v6_multimodal
from llm import agent
from llm.chain import responder_politica

router = APIRouter()

PAGINA_PRUEBA = Path(__file__).resolve().parent.parent / "static" / "index.html"
PAGINA_CHAT_LIBRE = PAGINA_PRUEBA.with_name("chat_libre.html")
PAGINA_MULTIMODAL = PAGINA_PRUEBA.with_name("multimodal.html")
PAGINA_MULTIMODAL_LIBRE = PAGINA_PRUEBA.with_name("multimodal_libre.html")
CARPETA_MUESTRAS = PAGINA_PRUEBA.parent.parent / "muestras"
EXTENSIONES_MUESTRAS = {".png", ".jpg", ".jpeg", ".webp", ".mp3", ".wav", ".webm"}


def requiere_api_key() -> None:
    """Devuelve un error claro en vez de un 500 si falta la clave de OpenAI."""
    if not openai_api_key():
        raise HTTPException(503, "Falta OPENAI_API_KEY: copia .env.example a .env, pon tu clave y reinicia el servidor.")


@router.get("/", include_in_schema=False)
def pagina_prueba() -> FileResponse:
    """Página web sencilla para probar el chatbot desde el navegador."""
    return FileResponse(PAGINA_PRUEBA)


@router.get("/chat-libre", include_in_schema=False)
def pagina_chat_libre() -> FileResponse:
    """Página de prueba del chatbot sin mensajes de ejemplo: se escribe libremente."""
    return FileResponse(PAGINA_CHAT_LIBRE)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/politicas", response_model=RespuestaTexto, dependencies=[Depends(requiere_api_key)])
def politicas(body: PreguntaPolitica) -> RespuestaTexto:
    """Paso 1: responde sobre políticas usando solo la cadena LCEL (sin memoria)."""
    return RespuestaTexto(respuesta=responder_politica(body.pregunta))


def _respuesta(resultado: dict) -> RespuestaChat | RespuestaPendiente:
    if resultado.get("estado") == "pendiente_confirmacion":
        return RespuestaPendiente(**resultado)
    return RespuestaChat(**resultado)


@router.post("/chat", response_model=RespuestaChat | RespuestaPendiente, dependencies=[Depends(requiere_api_key)])
def chat(body: MensajeChat):
    """Pasos 2 y 3: agente con memoria por thread_id y herramientas.

    Si el agente quiere reservar, devuelve estado "pendiente_confirmacion" y hay
    que llamar a /chat/confirmar."""
    try:
        return _respuesta(agent.enviar_mensaje(body.thread_id, body.mensaje))
    except agent.ConfirmacionPendiente:
        raise HTTPException(409, "Hay una acción pendiente de confirmar en esta conversación: usa /chat/confirmar.")


@router.post("/chat/confirmar", response_model=RespuestaChat | RespuestaPendiente, dependencies=[Depends(requiere_api_key)])
def chat_confirmar(body: Confirmacion):
    """Aprueba o rechaza la acción pendiente y reanuda el agente."""
    try:
        return _respuesta(agent.confirmar(body.thread_id, body.aprobar))
    except agent.ConfirmacionNoPendiente:
        raise HTTPException(409, "No hay ninguna acción pendiente de confirmar en esta conversación.")


# --- Proyecto12: agente multimodal (grafo v6) ------------------------------------------

@router.get("/multimodal-chat", include_in_schema=False)
def pagina_multimodal() -> FileResponse:
    """Página del agente multimodal: imagen, nota de voz, respuesta en audio e informes."""
    return FileResponse(PAGINA_MULTIMODAL)


@router.get("/multimodal-libre", include_in_schema=False)
def pagina_multimodal_libre() -> FileResponse:
    """Chat multimodal abierto (sin botones de ejemplo) con el guion de la demo al lado."""
    return FileResponse(PAGINA_MULTIMODAL_LIBRE)


@router.get("/muestras/{nombre}", include_in_schema=False)
def muestra(nombre: str) -> FileResponse:
    """Imágenes y notas de voz de ejemplo (muestras/) para la página de prueba."""
    ruta = (CARPETA_MUESTRAS / nombre).resolve()
    if ruta.parent != CARPETA_MUESTRAS.resolve() or ruta.suffix.lower() not in EXTENSIONES_MUESTRAS or not ruta.is_file():
        raise HTTPException(404, "Muestra no encontrada.")
    return FileResponse(ruta)


@router.post("/multimodal", response_model=RespuestaMultimodal, dependencies=[Depends(requiere_api_key)])
def multimodal(body: MensajeMultimodal) -> RespuestaMultimodal:
    """Un turno del agente v6 (texto, imagen y/o nota de voz) con memoria por thread_id."""
    imagen = {"imagen_b64": body.imagen_b64, "imagen_mime": body.imagen_mime} if body.imagen_b64 else None
    audio = {"audio_b64": body.audio_b64, "audio_formato": body.audio_formato.lower()} if body.audio_b64 else None
    r = v6_multimodal.enviar(v6_multimodal.obtener_grafo(), body.thread_id, body.texto, imagen, audio)
    observabilidad.flush()
    ruta_audio = r.pop("audio_respuesta")
    if ruta_audio:
        r["audio_b64"] = base64.b64encode(Path(ruta_audio).read_bytes()).decode()
        r["audio_formato"] = Path(ruta_audio).suffix.lstrip(".")
    r.pop("pasos", None)
    return RespuestaMultimodal(**r)


@router.get("/multimodal/coste/{thread_id}")
def coste_conversacion(thread_id: str) -> dict:
    """Coste de la conversación medido en Langfuse (sesión = thread_id)."""
    try:
        informe = observabilidad.coste_sesion(thread_id, espera_max=20)
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    return {**informe, "tabla": observabilidad.tabla_coste_markdown(informe)}
