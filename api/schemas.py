"""Modelos de entrada/salida de la API."""

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class PreguntaPolitica(BaseModel):
    pregunta: str = Field(..., min_length=1, examples=["¿Cuál es la política de devoluciones?"])


class RespuestaTexto(BaseModel):
    respuesta: str


class MensajeChat(BaseModel):
    thread_id: str = Field(..., min_length=1, examples=["conversacion-1"])
    mensaje: str = Field(..., min_length=1, examples=["¿Qué conciertos hay en Valencia?"])


class Confirmacion(BaseModel):
    thread_id: str = Field(..., min_length=1, examples=["conversacion-1"])
    aprobar: bool


class LlamadaHerramienta(BaseModel):
    nombre: str
    argumentos: dict[str, Any]


class AccionPendiente(BaseModel):
    accion: str
    argumentos: dict[str, Any]


class RespuestaChat(BaseModel):
    respuesta: str
    herramientas: list[LlamadaHerramienta] = []


class RespuestaPendiente(BaseModel):
    estado: Literal["pendiente_confirmacion"] = "pendiente_confirmacion"
    accion: str
    argumentos: dict[str, Any]
    acciones: list[AccionPendiente] = []
    herramientas: list[LlamadaHerramienta] = []


# --- Proyecto12: agente multimodal (v6) ------------------------------------------------

FORMATOS_AUDIO = {"webm", "mp3", "wav", "m4a", "mp4", "mpeg", "mpga", "ogg", "flac"}
MAX_BASE64 = 25 * 1024 * 1024 * 4 // 3  # 25 MB (límite de la API de transcripción de OpenAI)


class MensajeMultimodal(BaseModel):
    """Un turno: texto, una imagen y/o una nota de voz (en base64). Al menos uno."""

    thread_id: str = Field(..., min_length=1, examples=["conversacion-1"])
    texto: str = Field("", examples=["¿A qué hora abren puertas?"])
    imagen_b64: str | None = Field(None, max_length=MAX_BASE64)
    imagen_mime: str | None = Field(None, pattern=r"^image/(png|jpeg|jpg|webp|gif)$", examples=["image/png"])
    audio_b64: str | None = Field(None, max_length=MAX_BASE64)
    audio_formato: str | None = Field(None, examples=["webm"])

    @model_validator(mode="after")
    def _validar(self):
        if not (self.texto.strip() or self.imagen_b64 or self.audio_b64):
            raise ValueError("Envía al menos texto, una imagen o una nota de voz.")
        if self.imagen_b64 and not self.imagen_mime:
            raise ValueError("Falta imagen_mime (p. ej. image/png).")
        if self.audio_b64 and (self.audio_formato or "").lower() not in FORMATOS_AUDIO:
            raise ValueError(f"audio_formato debe ser uno de {sorted(FORMATOS_AUDIO)}.")
        return self


class FuenteInforme(BaseModel):
    id: str
    titulo: str
    url: str


class RespuestaMultimodal(BaseModel):
    respuesta: str
    modalidad: str
    ruta: str
    motivo_ruta: str
    transcripcion: str | None = None
    datos_imagen: dict[str, Any] | None = None
    herramientas: list[LlamadaHerramienta] = []
    fuentes: list[FuenteInforme] = []
    investigacion: dict[str, Any] | None = None
    audio_b64: str | None = None
    audio_formato: str | None = None
