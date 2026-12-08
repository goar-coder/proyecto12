"""Único punto donde se crea el cliente de OpenAI."""

from langchain_openai import ChatOpenAI

from config.settings import openai_api_key, openai_model, openai_temperature


def crear_modelo(modelo: str | None = None) -> ChatOpenAI:
    """Modelo de chat de OpenAI. `modelo` permite usar otro distinto del de OPENAI_MODEL
    (p. ej. el juez de la comparativa del CRAG)."""
    kwargs = {}
    # La temperatura solo se envía si está configurada: algunos modelos
    # (p. ej. los de razonamiento) rechazan este parámetro.
    # Con 0 las respuestas son más deterministas y menos propensas a inventar.
    temperatura = openai_temperature()
    if temperatura is not None:
        kwargs["temperature"] = temperatura
    return ChatOpenAI(model=modelo or openai_model(), api_key=openai_api_key(), **kwargs)
