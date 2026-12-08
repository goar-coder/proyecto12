# 2. Tabla de las 15 preguntas: RAG básico vs CRAG

Ejecución del 2026-12-07 con `python scripts/comparativa_crag.py`. Modelo del asistente: `gpt-6-luna`; búsqueda web: Tavily. Preguntas: 6 internas, 5 externas y 4 ambiguas o fuera de tema ([rag/preguntas.py](../rag/preguntas.py)). Respuestas completas y explicaciones del juez en [docs/resultados_crag.json](../docs/resultados_crag.json).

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

Leyenda:

- **Correcta**: ✅/❌. Si el sistema responde que no tiene información, se decide con una regla fija (correcto solo en las preguntas ambiguas o fuera de tema); en el resto, un juez LLM con salida estructurada (`gpt-4.1`), revisado a mano.
- **Cita**: comprobado en código: «sí» = cita al menos una fuente válida (las fuentes se validan contra los documentos que recibió el sistema); «no» = da datos sin citar; «—» = dice que no tiene la información, no hay nada que citar.
- **Inventa**: «⚠️ sí» si afirma algún dato que no está en los documentos que recibió.
- **Ruta del CRAG**: «directo» = todos los fragmentos internos eran relevantes; «web ×n» = n búsquedas web; «sin web (no buscable)» = la pregunta se consideró ambigua o ajena y no se buscó en la web.

## Totales (correctas · citan fuente · inventan)

| Categoría | RAG básico: correctas / citan / inventan | CRAG: correctas / citan / inventan |
| --- | :-: | :-: |
| interna (6) | 6/6 · 6 · 0 | 6/6 · 6 · 0 |
| externa (5) | 0/5 · 0 · 0 | 5/5 · 5 · 0 |
| ambigua (4) | 3/4 · 1 · 0 | 4/4 · 0 · 0 |
| **Total (15)** | 9/15 · 7 · 0 | 15/15 · 11 · 0 |

## Revisión manual de los veredictos del juez

- Sin correcciones: todos los veredictos revisados coinciden con el criterio.

## Extra: CRAG con reranking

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
