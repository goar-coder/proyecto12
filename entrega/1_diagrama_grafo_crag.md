# 1. Diagrama del grafo CRAG

Generado con `get_graph().draw_mermaid()` / `draw_mermaid_png()` a partir del grafo compilado de [grafos/v5_crag.py](../grafos/v5_crag.py) (`python scripts/generar_diagramas.py`). Las aristas continuas son fijas y las discontinuas, condicionales.

![Grafo CRAG](1_diagrama_grafo_crag.png)

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	recuperar(recuperar)
	evaluar_documentos(evaluar_documentos)
	reescribir_consulta(reescribir_consulta)
	buscar_web(buscar_web)
	generar(generar)
	__end__([<p>__end__</p>]):::last
	__start__ --> recuperar;
	buscar_web --> evaluar_documentos;
	evaluar_documentos -.-> generar;
	evaluar_documentos -.-> reescribir_consulta;
	recuperar --> evaluar_documentos;
	reescribir_consulta -.-> buscar_web;
	reescribir_consulta -.-> generar;
	generar --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

## Nodos

| Nodo | Responsabilidad |
| --- | --- |
| `recuperar` | Obtiene los 4 fragmentos más parecidos de PostgreSQL + pgvector |
| `evaluar_documentos` | Un LLM califica cada fragmento como relevante o no, con salida estructurada (`EvaluacionDocumento`: `relevante` «si»/«no» + `motivo`) |
| `reescribir_consulta` | Reformula la pregunta para un buscador (`ConsultaReescrita`); marca `buscable=false` si es ambigua o ajena a EventHub |
| `buscar_web` | Busca con la consulta reescrita en Tavily y añade los resultados al contexto |
| `generar` | Responde solo con los documentos relevantes y cita cada dato: `[I1]` documento interno, `[W1]` URL |

## Aristas condicionales

- `evaluar_documentos → generar` si **todos** los fragmentos internos son relevantes.
- `evaluar_documentos → reescribir_consulta` si hay **alguno irrelevante o ninguno relevante**. Después de `buscar_web`, basta con que algún resultado sea relevante para ir a `generar`.
- `reescribir_consulta → buscar_web` si la consulta es buscable; `→ generar` si no lo es (pregunta ambigua o fuera de tema).
- **Límite de reintentos**: `MAX_INTENTOS = 2`. Al alcanzarlo, `evaluar_documentos → generar` con lo que haya; sin documentos relevantes, `generar` responde que no tiene información suficiente. Así el ciclo `evaluar → reescribir → buscar_web → evaluar` no puede entrar en bucle.
