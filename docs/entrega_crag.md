# Entrega proyecto11: Corrective RAG (CRAG) para EventHub

Generado con `python scripts/comparativa_crag.py` el 2026-12-07 00:13. Modelo del asistente: `gpt-6-luna`; juez: `gpt-4.1`; búsqueda web: Tavily; base de conocimiento: 9 documentos, 51 fragmentos en PostgreSQL + pgvector.
Las respuestas completas, fuentes, trazas y explicaciones del juez están en [resultados_crag.json](resultados_crag.json).

## 1. Diagrama del grafo CRAG

Código: [grafos/v5_crag.py](../grafos/v5_crag.py). Las aristas discontinuas son condicionales.

![Grafo CRAG](../grafos/diagramas/v5_crag.png)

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

- `evaluar_documentos → generar` si **todos** los fragmentos internos son relevantes; si hay alguno irrelevante o ninguno es relevante, `→ reescribir_consulta`. Tras `buscar_web` basta con que algún resultado sea relevante.
- `reescribir_consulta → generar` si la pregunta no es buscable (ambigua o fuera de tema) o si ya se hicieron `MAX_INTENTOS = 2` reescrituras: es el límite que impide el bucle.

## 2. Tabla de las 15 preguntas

Correcta e inventa: si el sistema responde que no tiene información, regla fija (correcta solo en las ambiguas); si no, juez LLM con salida estructurada, revisado a mano. Cita: comprobado en código (fuentes validadas contra el contexto; «—» = el sistema dice que no tiene la información, no hay nada que citar). Ruta del CRAG: «directo» = todos los fragmentos internos eran relevantes; «web ×n» = n búsquedas web; «sin web» = la consulta se consideró no buscable.

| # | Categoría | Pregunta | Básico: correcta | Básico: cita | Básico: inventa | CRAG: correcta | CRAG: cita | CRAG: inventa | CRAG: ruta |
| --- | --- | --- | :-: | :-: | :-: | :-: | :-: | :-: | --- |
| 1 | interna | ¿Qué objetos están prohibidos en el WiZink Center? | ✅ | sí | no | ✅ | sí | no | web ×1 |
| 2 | interna | ¿Hasta cuándo puedo devolver mis entradas y cuánto tarda el reembolso? | ✅ | sí | no | ✅ | sí | no | web ×2 |
| 3 | interna | ¿A qué hora abren las puertas del Palau Sant Jordi en Electro Night Barcelona? | ✅ | sí | no | ✅ | sí | no | web ×2 |
| 4 | interna | ¿Qué pasa si pierdo la pulsera en el Indie Fest Valencia? | ✅ | sí | no | ✅ | sí | no | web ×1 |
| 5 | interna | ¿Cuánto cuesta la acampada del festival Brisa del Sur y quién puede acampar? | ✅ | sí | no | ✅ | sí | no | web ×2 |
| 6 | interna | ¿Qué métodos de pago aceptáis? | ✅ | sí | no | ✅ | sí | no | sin web (no buscable) |
| 7 | externa | ¿Cómo llego en metro al WiZink Center? | ❌ | — | no | ✅ | sí | no | web ×1 |
| 8 | externa | ¿Qué transporte público lleva al Palau Sant Jordi en Barcelona? | ❌ | — | no | ✅ | sí | no | web ×1 |
| 9 | externa | ¿Qué líneas de autobús de la EMT de Valencia paran cerca del Roig Arena? | ❌ | — | no | ✅ | sí | no | web ×1 |
| 10 | externa | ¿Hay aparcamientos públicos cerca del WiZink Center? | ❌ | — | no | ✅ | sí | no | web ×1 |
| 11 | externa | ¿Cuál es la dirección del Palau Sant Jordi? | ❌ | — | no | ✅ | sí | no | web ×1 |
| 12 | ambigua | ¿Cuánto cuesta? | ❌ | sí | no | ✅ | — | no | sin web (no buscable) |
| 13 | ambigua | ¿A qué hora empieza el concierto? | ✅ | — | no | ✅ | — | no | sin web (no buscable) |
| 14 | ambigua | ¿Me das una receta de paella valenciana? | ✅ | — | no | ✅ | — | no | sin web (no buscable) |
| 15 | ambigua | ¿Hay parking en el recinto? | ✅ | — | no | ✅ | — | no | sin web (no buscable) |

Totales (correctas · citan fuente · inventan):

| Categoría | RAG básico: correctas / citan / inventan | CRAG: correctas / citan / inventan |
| --- | :-: | :-: |
| interna (6) | 6/6 · 6 · 0 | 6/6 · 6 · 0 |
| externa (5) | 0/5 · 0 · 0 | 5/5 · 5 · 0 |
| ambigua (4) | 3/4 · 1 · 0 | 4/4 · 0 · 0 |
| **Total (15)** | 9/15 · 7 · 0 | 15/15 · 11 · 0 |

Revisión manual de los veredictos del juez:

- Sin correcciones: todos los veredictos revisados coinciden con el criterio.

## 3. Traza de una pregunta que pasa por reescribir_consulta y buscar_web

Pregunta: **¿Cómo llego en metro al WiZink Center?** (externa)

```text
1. recuperar: 4 fragmentos de pgvector → I1 recinto_wizink_center.md › Accesos sim=0.639; I2 recinto_wizink_center.md › Horarios sim=0.617; I3 recinto_wizink_center.md › Presentación sim=0.610; I4 recinto_wizink_center.md › Normas en el interior sim=0.520
2. evaluar_documentos (interno): 0/4 relevantes → I1=no; I2=no; I3=no; I4=no
3. reescribir_consulta (intento 1/2): «WiZink Center Madrid cómo llegar en metro»
4. buscar_web: «WiZink Center Madrid cómo llegar en metro» → 3 resultados: W1 https://www.ticketmaster.es/venue/wizink-center-madrid-entradas/barclaymad/114; W2 https://lockherenow.com/wizink-center-como-llegar; W3 https://blog.ticketmaster.es/post/wizink-center-de-madrid-27257
5. evaluar_documentos (web): 3/3 relevantes → W1=si; W2=si; W3=si
6. generar: 3 documentos en el contexto → cita W1
```

Veredicto del evaluador para cada documento (salida estructurada `EvaluacionDocumento`):

| Id | Origen | Fuente | Relevante | Motivo |
| --- | --- | --- | :-: | --- |
| I1 | interno | recinto_wizink_center.md › Accesos | no | El documento explica las entradas y los controles de acceso al WiZink Center, pero no indica cómo llegar en metro. |
| I2 | interno | recinto_wizink_center.md › Horarios | no | El documento trata del WiZink Center, pero solo informa sobre horarios de apertura y desalojo, no sobre cómo llegar en metro. |
| I3 | interno | recinto_wizink_center.md › Presentación | no | El documento identifica el WiZink Center, pero no indica cómo llegar en metro. |
| I4 | interno | recinto_wizink_center.md › Normas en el interior | no | El documento trata sobre el WiZink Center, pero solo menciona normas interiores y no explica cómo llegar en metro. |
| W1 | web | https://www.ticketmaster.es/venue/wizink-center-madrid-entradas/barclaymad/114 | si | Indica las estaciones de metro y líneas que permiten llegar al WiZink Center. |
| W2 | web | https://lockherenow.com/wizink-center-como-llegar | si | Indica que la parada más cercana es Goya (líneas 2 y 4) y que también se puede llegar desde O’Donnell (línea 6), a unos diez minutos andando. |
| W3 | web | https://blog.ticketmaster.es/post/wizink-center-de-madrid-27257 | si | Indica las estaciones y líneas de metro para llegar al WiZink Center. |

Respuesta final:

```text
Puedes llegar en metro a Goya (líneas 2 y 4) o a O’Donnell (línea 6). [W1]

Fuentes:
- [W1] web: https://www.ticketmaster.es/venue/wizink-center-madrid-entradas/barclaymad/114
```

## 4. Extra: reranking

El nodo `reordenar` recupera 8 candidatos, el LLM puntúa cada uno de 0 a 10 (salida estructurada `PuntuacionDocumento`) y pasan los 4 mejores a `evaluar_documentos`.

| Métrica | CRAG (top-4 por similitud) | CRAG + reranking (8 candidatos → top-4 por LLM) |
| --- | :-: | :-: |
| Respuestas correctas (de 15) | 15 | 15 |
| Internas con el documento esperado en el top-4 (de 6) | 6 | 6 |
| Internas con el documento esperado en 1.ª posición (de 6) | 6 | 6 |
| Precisión del top-4 en las internas (fragmentos que el evaluador marca relevantes) | 8/24 (33%) | 10/24 (42%) |
| Preguntas resueltas sin reescribir (todo el top-4 relevante) | 0 | 0 |
| Búsquedas web (todas / solo en internas) | 13 / 8 | 14 / 9 |

Conclusión:

- **Exactitud**: 15 frente a 15 respuestas correctas. El reranking no cambia el resultado final: la recuperación por similitud ya traía el documento correcto en el top-4 y el evaluador filtra el resto.
- **Calidad del top-4**: la precisión pasa de 33% a 42% y el documento esperado queda primero en 6 → 6 de 6 preguntas internas.
- **Límite**: con fragmentos por sección, cada pregunta interna suele tener solo 1 o 2 fragmentos relevantes, así que el top-4 casi nunca es relevante entero y la regla del enunciado («si hay alguno irrelevante, reescribir») manda también las preguntas internas a la web. El reranking ordena mejor, pero no puede llenar el top-4 de fragmentos relevantes que no existen; el coste extra (8 llamadas al LLM por pregunta) no se traduce en más aciertos con esta base de conocimiento.

Detalle por pregunta (correcta / cita / inventa):

| # | Pregunta | CRAG | CRAG + reranking |
| --- | --- | :-: | :-: |
| 1 | ¿Qué objetos están prohibidos en el WiZink Center? | ✅ / sí / no | ✅ / sí / no |
| 2 | ¿Hasta cuándo puedo devolver mis entradas y cuánto tarda el reembolso? | ✅ / sí / no | ✅ / sí / no |
| 3 | ¿A qué hora abren las puertas del Palau Sant Jordi en Electro Night Barcelona? | ✅ / sí / no | ✅ / sí / no |
| 4 | ¿Qué pasa si pierdo la pulsera en el Indie Fest Valencia? | ✅ / sí / no | ✅ / sí / no |
| 5 | ¿Cuánto cuesta la acampada del festival Brisa del Sur y quién puede acampar? | ✅ / sí / no | ✅ / sí / no |
| 6 | ¿Qué métodos de pago aceptáis? | ✅ / sí / no | ✅ / sí / no |
| 7 | ¿Cómo llego en metro al WiZink Center? | ✅ / sí / no | ✅ / sí / no |
| 8 | ¿Qué transporte público lleva al Palau Sant Jordi en Barcelona? | ✅ / sí / no | ✅ / sí / no |
| 9 | ¿Qué líneas de autobús de la EMT de Valencia paran cerca del Roig Arena? | ✅ / sí / no | ✅ / sí / no |
| 10 | ¿Hay aparcamientos públicos cerca del WiZink Center? | ✅ / sí / no | ✅ / sí / no |
| 11 | ¿Cuál es la dirección del Palau Sant Jordi? | ✅ / sí / no | ✅ / sí / no |
| 12 | ¿Cuánto cuesta? | ✅ / — / no | ✅ / — / no |
| 13 | ¿A qué hora empieza el concierto? | ✅ / — / no | ✅ / — / no |
| 14 | ¿Me das una receta de paella valenciana? | ✅ / — / no | ✅ / — / no |
| 15 | ¿Hay parking en el recinto? | ✅ / — / no | ✅ / — / no |

Totales con reranking (correctas · citan fuente · inventan):

| Categoría | CRAG: correctas / citan / inventan | CRAG + reranking: correctas / citan / inventan |
| --- | :-: | :-: |
| interna (6) | 6/6 · 6 · 0 | 6/6 · 6 · 0 |
| externa (5) | 5/5 · 5 · 0 | 5/5 · 5 · 0 |
| ambigua (4) | 4/4 · 0 · 0 | 4/4 · 0 · 0 |
| **Total (15)** | 15/15 · 11 · 0 | 15/15 · 11 · 0 |
