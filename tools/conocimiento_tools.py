"""Herramienta sobre la base de conocimiento de EventHub (pgvector, proyecto11).

Da al agente v6 los datos que no están en el catálogo: recintos (apertura de puertas,
accesos, normas), festivales, FAQ y políticas de entradas digitales y privacidad.
Se construye con una fábrica para que los tests inyecten un recuperador falso.
"""

import json
from typing import Callable

from langchain_core.tools import StructuredTool

K_FRAGMENTOS = 4

DESCRIPCION = """Busca información oficial de EventHub en su base de conocimiento.

Úsala para preguntas sobre recintos (a qué hora abren las puertas, accesos, puertas por
sector, objetos permitidos, salidas y reentradas), festivales (fechas, abonos, acampada,
pulseras), entradas digitales, privacidad y preguntas frecuentes. NO sirve para el catálogo
de eventos ni para pedidos (usa buscar_eventos y consultar_pedido).

Args:
    pregunta: La pregunta concreta, con el nombre del recinto, festival o evento si se conoce,
        p. ej. "¿A qué hora abren las puertas del WiZink Center?".

Returns:
    Lista JSON de fragmentos [{"fuente", "contenido"}] ordenados por parecido, o
    {"error": ...} si la base de conocimiento no está disponible."""


def _recuperador_por_defecto(pregunta: str, k: int):
    from rag.recuperador import recuperar  # perezoso: solo cuando se usa la herramienta

    return recuperar(pregunta, k)


def crear_buscar_informacion(recuperador: Callable | None = None) -> StructuredTool:
    """Herramienta `buscar_informacion`. `recuperador(pregunta, k)` devuelve objetos con
    `.cita` y `.contenido` (rag.recuperador.Fragmento) o dicts con «fuente» y «contenido»."""
    recuperar = recuperador or _recuperador_por_defecto

    def buscar_informacion(pregunta: str) -> str:
        try:
            fragmentos = recuperar(pregunta, K_FRAGMENTOS)
        except Exception as e:  # BD caída, sin embeddings...
            return json.dumps({"error": f"Base de conocimiento no disponible ({type(e).__name__})."},
                              ensure_ascii=False)
        salida = [
            {"fuente": f["fuente"], "contenido": f["contenido"]} if isinstance(f, dict)
            else {"fuente": f.cita, "contenido": f.contenido}
            for f in fragmentos
        ]
        return json.dumps(salida, ensure_ascii=False)

    return StructuredTool.from_function(buscar_informacion, name="buscar_informacion", description=DESCRIPCION)
