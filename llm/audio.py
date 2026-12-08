"""Voz: transcripción (speech to text) y síntesis (text to speech) con la API de OpenAI.

Usa el SDK `openai` directamente (LangChain no tiene un envoltorio para estos endpoints),
pero sigue dentro de llm/, que es la única capa que habla con OpenAI. Como estas llamadas no
pasan por el CallbackHandler de Langfuse, cada una se registra a mano con su uso y su coste.
"""

import io
import struct
from dataclasses import dataclass
from functools import lru_cache

from config import settings
from observabilidad import generacion_manual

INSTRUCCIONES_VOZ = ("Habla en español de España, con un tono cercano y profesional de atención "
                     "al cliente, a ritmo tranquilo.")


@lru_cache(maxsize=1)
def _cliente():
    if not settings.openai_api_key():
        raise RuntimeError("Falta OPENAI_API_KEY para transcribir o sintetizar audio.")
    from openai import OpenAI

    return OpenAI(api_key=settings.openai_api_key())


@dataclass
class AudioSintetizado:
    datos: bytes
    formato: str          # "wav"
    segundos: float


def coste_transcripcion(uso) -> tuple[dict[str, int], dict[str, float]]:
    """(usage_details, cost_details) de una transcripción a partir de `response.usage`."""
    if uso is None:
        return {}, {}
    if getattr(uso, "type", None) == "duration":  # modelos que cobran por segundo (whisper-1)
        segundos = float(uso.seconds)
        return {"segundos": int(round(segundos))}, {"total": segundos / 60 * 0.006}
    detalles = getattr(uso, "input_token_details", None)
    audio = getattr(detalles, "audio_tokens", None) or uso.input_tokens
    texto = getattr(detalles, "text_tokens", None) or 0
    salida = uso.output_tokens
    coste = {
        "input_audio": audio * settings.precio_stt_audio_1m() / 1e6,
        "input_text": texto * settings.precio_stt_texto_entrada_1m() / 1e6,
        "output": salida * settings.precio_stt_texto_salida_1m() / 1e6,
    }
    return ({"input_audio": audio, "input_text": texto, "output": salida},
            {**coste, "total": sum(coste.values())})


def transcribir(audio: bytes, formato: str = "webm") -> str:
    """Nota de voz → texto (en español)."""
    modelo = settings.modelo_stt()
    respuesta = _cliente().audio.transcriptions.create(
        model=modelo, file=(f"nota_de_voz.{formato}", io.BytesIO(audio)), language="es",
    )
    texto = respuesta.text.strip()
    uso, coste = coste_transcripcion(getattr(respuesta, "usage", None))
    generacion_manual("transcribir-audio", modelo, {"formato": formato, "bytes": len(audio)}, texto, uso, coste)
    return texto


def duracion_wav(datos: bytes) -> float:
    """Segundos de un WAV PCM. Lee la cabecera (frecuencia, canales, bits) y usa el tamaño
    real de los datos: la API en streaming puede dejar el tamaño de la cabecera sin rellenar."""
    if len(datos) < 44 or datos[:4] != b"RIFF":
        return 0.0
    canales, frecuencia = struct.unpack_from("<HI", datos, 22)
    bits = struct.unpack_from("<H", datos, 34)[0]
    inicio = datos.find(b"data")
    inicio = inicio + 8 if inicio != -1 else 44
    bytes_por_segundo = frecuencia * canales * bits // 8
    return (len(datos) - inicio) / bytes_por_segundo if bytes_por_segundo else 0.0


def sintetizar(texto: str) -> AudioSintetizado:
    """Texto → audio WAV. WAV (y no mp3) para conocer la duración exacta y calcular el coste."""
    modelo = settings.modelo_tts()
    kwargs = {"instructions": INSTRUCCIONES_VOZ} if "gpt-4o" in modelo else {}
    respuesta = _cliente().audio.speech.create(
        model=modelo, voice=settings.voz_tts(), input=texto, response_format="wav", **kwargs,
    )
    datos = respuesta.read() if hasattr(respuesta, "read") else respuesta.content
    segundos = duracion_wav(datos)
    coste = segundos / 60 * settings.precio_tts_minuto()
    generacion_manual(
        "sintetizar-voz", modelo, texto, {"formato": "wav", "segundos": round(segundos, 1)},
        usage={"caracteres": len(texto), "segundos": int(round(segundos))},
        coste={"total": coste}, metadata={"voz": settings.voz_tts()},
    )
    return AudioSintetizado(datos=datos, formato="wav", segundos=segundos)
