"""Dobles de prueba del agente v6: modelo, recuperador, buscador, STT y TTS falsos (sin red)."""

import io
import time
import wave
from dataclasses import dataclass

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda


class ModeloV6(GenericFakeChatModel):
    """Modelo guionizado: `messages` son las respuestas de chat (texto o tool_calls) en orden y
    `estructuradas` las de cada esquema de with_structured_output (nombre → lista de respuestas;
    un elemento Exception se lanza). Guarda lo que recibe para inspeccionar los prompts."""

    estructuradas: dict = {}
    recibido: list = []
    recibido_estructurado: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.recibido.append(list(messages))
        mensaje = next(self.messages)
        if isinstance(mensaje, str):
            mensaje = AIMessage(mensaje)
        return ChatResult(generations=[ChatGeneration(message=mensaje)])

    def with_structured_output(self, esquema, **kwargs):
        def responder(mensajes):
            self.recibido_estructurado.append((esquema.__name__, mensajes))
            cola = self.estructuradas.get(esquema.__name__)
            if not cola:
                raise AssertionError(f"Sin respuesta guionizada para {esquema.__name__}")
            respuesta = cola.pop(0)
            if isinstance(respuesta, Exception):
                raise respuesta
            return esquema.model_validate(respuesta) if isinstance(respuesta, dict) else respuesta
        return RunnableLambda(responder)


def modelo(chat=(), **estructuradas) -> ModeloV6:
    return ModeloV6(messages=iter(list(chat)), estructuradas={k: list(v) for k, v in estructuradas.items()},
                    recibido=[], recibido_estructurado=[])


def ruta(nombre: str, motivo: str = "motivo de prueba") -> dict:
    return {"ruta": nombre, "motivo": motivo}


def wav_silencio(segundos: float = 1.0, frecuencia: int = 24000) -> bytes:
    salida = io.BytesIO()
    with wave.open(salida, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(frecuencia)
        w.writeframes(b"\x00\x00" * int(segundos * frecuencia))
    return salida.getvalue()


@dataclass
class AudioFalso:
    datos: bytes
    formato: str = "wav"
    segundos: float = 1.0


class Sintetizador:
    def __init__(self):
        self.textos: list[str] = []

    def __call__(self, texto):
        self.textos.append(texto)
        return AudioFalso(wav_silencio())


class Transcriptor:
    def __init__(self, texto):
        self.texto, self.llamadas = texto, []

    def __call__(self, datos, formato):
        self.llamadas.append((datos, formato))
        return self.texto


class Buscador:
    """Buscador web falso: resultados por consulta (o los mismos para todas) y espera opcional."""

    def __init__(self, resultados=None, espera: float = 0.0):
        self.resultados, self.espera, self.consultas = resultados, espera, []

    def __call__(self, consulta):
        self.consultas.append(consulta)
        if self.espera:
            time.sleep(self.espera)
        if callable(self.resultados):
            return self.resultados(consulta)
        if self.resultados is not None:
            return list(self.resultados)
        return [{"url": f"https://ejemplo.org/{len(self.consultas)}", "titulo": f"Página {consulta}",
                 "contenido": f"Información sobre {consulta}."}]


def recuperador_wizink(pregunta, k):
    return [{"fuente": "recinto_wizink_center.md › Horarios",
             "contenido": "Las puertas abren 2 horas antes del inicio del concierto."}]
