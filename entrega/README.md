# Entrega proyecto11: Corrective RAG (CRAG) para EventHub

| Entregable | Archivo |
| --- | --- |
| El diagrama del grafo CRAG | [1_diagrama_grafo_crag.md](1_diagrama_grafo_crag.md) ([PNG](1_diagrama_grafo_crag.png), [Mermaid](1_diagrama_grafo_crag.mmd)) |
| Tabla con las 15 preguntas: correcta, cita la fuente y se inventa algo, por sistema | [2_tabla_15_preguntas.md](2_tabla_15_preguntas.md) |
| Traza de una pregunta que pasa por `reescribir_consulta` y `buscar_web` | [3_traza_reescribir_y_buscar_web.md](3_traza_reescribir_y_buscar_web.md) |

Resumen (correctas · citan fuente · inventan):

| Categoría | RAG básico: correctas / citan / inventan | CRAG: correctas / citan / inventan |
| --- | :-: | :-: |
| interna (6) | 6/6 · 6 · 0 | 6/6 · 6 · 0 |
| externa (5) | 0/5 · 0 · 0 | 5/5 · 5 · 0 |
| ambigua (4) | 3/4 · 1 · 0 | 4/4 · 0 · 0 |
| **Total (15)** | 9/15 · 7 · 0 | 15/15 · 11 · 0 |

Todo se regenera con `python scripts/comparativa_crag.py` (o `--solo-informe` para rehacer los archivos desde `docs/resultados_crag.json` sin llamar a las APIs). Documentación del sistema: [docs/crag.md](../docs/crag.md).
