"""Piezas compartidas por las versiones del grafo."""

import json
from pathlib import Path

from langchain_core.messages import AIMessage, ToolMessage

from llm.prompts import REGLAS_POLITICAS, cargar_politicas

CARPETA_DIAGRAMAS = Path(__file__).resolve().parent / "diagramas"

_REGLAS_HERRAMIENTAS = """\
Reglas para usar herramientas:
- Para cualquier dato de eventos (qué hay, fechas, precios, disponibilidad) usa SIEMPRE
  buscar_eventos; no respondas de memoria. Pasa siempre los filtros que conozcas
  (ciudad, categoría y mes) en vez de buscar sin filtros.
- Si la pregunta habla de un mes («en diciembre», «ese mes», «el mismo mes que…»),
  usa SIEMPRE el filtro mes con formato AAAA-MM (p. ej. "2026-12"), deduciéndolo de
  la fecha que ya conozcas si hace falta.
- Para el estado de un pedido usa SIEMPRE consultar_pedido. Necesitas el id del pedido
  (p. ej. EH-1001) y el email de compra; si falta alguno, pídelo antes de llamar.
  Si la herramienta no lo verifica, no des pistas sobre si el pedido existe.
- Puedes encadenar herramientas: por ejemplo, consultar un pedido para saber su evento
  y después buscar otros eventos parecidos.
- Si no tienes una herramienta para algo, dilo y sugiere contactar con soporte."""


def prompt_sistema(con_herramientas: bool = False) -> str:
    """Prompt de sistema de EventHub con las políticas.

    v2 y v3 no tienen herramientas; v4 añade las reglas para usarlas."""
    partes = [
        "Eres el asistente de atención al cliente de EventHub, una plataforma de venta de entradas.",
        "Usa el contexto de la conversación para entender referencias como «esos» o «el más barato».",
        REGLAS_POLITICAS,
    ]
    if con_herramientas:
        partes.append(_REGLAS_HERRAMIENTAS)
    else:
        partes.append(
            "No tienes acceso al catálogo de eventos ni a los pedidos: si te preguntan por ellos, "
            "dilo y sugiere contactar con soporte."
        )
    partes.append(f"=== POLÍTICAS DE EVENTHUB ===\n{cargar_politicas()}\n=== FIN DE LAS POLÍTICAS ===")
    return "\n\n".join(partes)


def ejecutar_tool_calls(ai: AIMessage, herramientas_por_nombre: dict) -> list[ToolMessage]:
    """Ejecuta cada tool_call de `ai` y devuelve un ToolMessage por llamada (nodo de
    herramientas escrito a mano de v4 y v6). Una herramienta desconocida o con argumentos
    inválidos no rompe el turno: devuelve un ToolMessage con status="error"."""
    resultados = []
    for llamada in ai.tool_calls:
        herramienta = herramientas_por_nombre.get(llamada["name"])
        if herramienta is None:
            contenido, estado_msg = json.dumps(
                {"error": f"La herramienta {llamada['name']!r} no existe."}, ensure_ascii=False
            ), "error"
        else:
            try:
                contenido, estado_msg = herramienta.invoke(llamada["args"]), "success"
            except Exception as e:  # argumentos inválidos, error de E/S...
                contenido, estado_msg = json.dumps({"error": str(e)}, ensure_ascii=False), "error"
        # Cada ToolMessage debe llevar el id de su tool_call: así el modelo sabe a qué responde.
        resultados.append(ToolMessage(
            content=contenido, tool_call_id=llamada["id"], name=llamada["name"], status=estado_msg,
        ))
    return resultados


def cerrar_tool_calls_pendientes(ai: AIMessage, mensaje_final: str) -> list:
    """Responde con error a las tool_calls que no se van a ejecutar (OpenAI rechaza un
    AIMessage con tool_calls sin sus ToolMessage) y añade un mensaje final amable."""
    pendientes = [
        ToolMessage(
            content=json.dumps({"error": "No ejecutada: límite de pasos alcanzado."}, ensure_ascii=False),
            tool_call_id=llamada["id"], name=llamada["name"], status="error",
        )
        for llamada in ai.tool_calls
    ]
    return [*pendientes, AIMessage(mensaje_final)]


def guardar_diagrama_png(grafo, nombre: str, xray: bool = False) -> Path:
    """Guarda el diagrama como imagen en grafos/diagramas/<nombre>.png.

    Usa draw_mermaid_png(), que por defecto renderiza el texto Mermaid con el
    servicio en línea mermaid.ink: necesita conexión a internet."""
    CARPETA_DIAGRAMAS.mkdir(exist_ok=True)
    ruta = CARPETA_DIAGRAMAS / f"{nombre}.png"
    ruta.write_bytes(grafo.get_graph(xray=xray).draw_mermaid_png())
    return ruta


def guardar_diagrama(grafo, nombre: str, xray: bool = False) -> Path:
    """Guarda el diagrama Mermaid del grafo compilado en grafos/diagramas/<nombre>.mmd.

    Con xray=True se dibujan también los nodos de los subgrafos (v6: `investigar`)."""
    CARPETA_DIAGRAMAS.mkdir(exist_ok=True)
    ruta = CARPETA_DIAGRAMAS / f"{nombre}.mmd"
    ruta.write_text(grafo.get_graph(xray=xray).draw_mermaid(), encoding="utf-8")
    return ruta
