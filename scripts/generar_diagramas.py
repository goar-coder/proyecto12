"""Genera los diagramas de las versiones 1, 4, 5 (CRAG, con y sin reranking) y 6 en grafos/diagramas/.

- <v>.mmd: texto Mermaid con draw_mermaid() (sin red).
- <v>.png: imagen con draw_mermaid_png(), que usa el servicio mermaid.ink
  (necesita internet; si falla, se avisa y se conservan los .mmd).

La v6 se dibuja con xray=True para que se vean los nodos del subgrafo `investigar`.

La estructura del grafo no depende del LLM, así que v4 y v5 se construyen con un
modelo falso (y la v5 con recuperador y buscador falsos): no hace falta OPENAI_API_KEY,
ni PostgreSQL ni Tavily.

Uso:  python scripts/generar_diagramas.py [--sin-png]
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel  # noqa: E402

from grafos import v1_grafo_simple, v4_herramientas, v5_crag, v6_multimodal  # noqa: E402
from grafos.comun import guardar_diagrama, guardar_diagrama_png  # noqa: E402


class _ModeloSoloEstructura(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

    def with_structured_output(self, schema, **kwargs):
        return self


def _sin_datos(*args, **kwargs):
    return []


def main() -> None:
    grafos = {
        "v1": v1_grafo_simple.construir_grafo(),
        "v4": v4_herramientas.construir_grafo(_ModeloSoloEstructura(messages=iter([]))),
        "v5_crag": v5_crag.construir_grafo(_ModeloSoloEstructura(messages=iter([])), _sin_datos, _sin_datos),
        "v5_crag_reranking": v5_crag.construir_grafo(
            _ModeloSoloEstructura(messages=iter([])), _sin_datos, _sin_datos, reranking=True
        ),
        "v6": v6_multimodal.construir_grafo(
            _ModeloSoloEstructura(messages=iter([])), buscador_web=_sin_datos, recuperador=_sin_datos,
            extractor_imagen=_sin_datos, transcriptor=_sin_datos, sintetizador=_sin_datos,
        ),
    }
    xray = {"v6"}
    for nombre, grafo in grafos.items():
        print(f"Diagrama {nombre}: {guardar_diagrama(grafo, nombre, xray=nombre in xray).relative_to(RAIZ)}")
        if "--sin-png" in sys.argv:
            continue
        try:
            print(f"Imagen   {nombre}: {guardar_diagrama_png(grafo, nombre, xray=nombre in xray).relative_to(RAIZ)}")
        except Exception as e:  # sin conexión, mermaid.ink caído...
            print(f"No se pudo generar {nombre}.png ({type(e).__name__}: {e}). Se conserva el .mmd.")


if __name__ == "__main__":
    main()
