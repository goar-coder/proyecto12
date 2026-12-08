"""Recuperación de fragmentos por similitud en pgvector."""

from dataclasses import dataclass

from llm.embeddings import generar_embedding
from rag.db import conectar

TOP_K = 4


@dataclass
class Fragmento:
    id: int
    contenido: str
    metadata: dict
    similitud: float

    @property
    def archivo(self) -> str:
        return self.metadata.get("archivo") or self.metadata.get("documento", "?")

    @property
    def cita(self) -> str:
        """Referencia legible: archivo › sección."""
        seccion = self.metadata.get("seccion")
        return f"{self.archivo} › {seccion}" if seccion else self.archivo


def recuperar(pregunta: str, k: int = TOP_K) -> list[Fragmento]:
    """Los k fragmentos más parecidos a la pregunta (similitud coseno)."""
    vector = generar_embedding(pregunta)  # fuera de la consulta a la BD
    with conectar() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM buscar_fragmentos_similares(%s, %s)", (vector, k))
        return [Fragmento(*fila) for fila in cur.fetchall()]
