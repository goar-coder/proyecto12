"""Embeddings de OpenAI para la base de conocimiento (único punto que los pide)."""

from functools import lru_cache

import numpy as np
from langchain_openai import OpenAIEmbeddings

from config.settings import modelo_embedding, openai_api_key

DIMENSIONES = 1536  # debe coincidir con vector(1536) en rag/schema.sql


@lru_cache(maxsize=1)
def _cliente() -> OpenAIEmbeddings:
    if not openai_api_key():
        raise RuntimeError("Falta OPENAI_API_KEY para generar embeddings.")
    return OpenAIEmbeddings(model=modelo_embedding(), api_key=openai_api_key())


def generar_embeddings(textos: list[str]) -> list[np.ndarray]:
    """Embeddings de varios textos (mismo orden que la entrada), en float32."""
    if not textos:
        return []
    vectores = _cliente().embed_documents(textos)
    return [np.asarray(v, dtype=np.float32) for v in vectores]


def generar_embedding(texto: str) -> np.ndarray:
    return np.asarray(_cliente().embed_query(texto), dtype=np.float32)
