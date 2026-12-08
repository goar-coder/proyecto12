# 3. Traza de una pregunta que pasa por reescribir_consulta y buscar_web

Ejecución del 2026-12-07. Cada nodo del grafo añade una línea al campo `traza` del estado (`python -m grafos.v5_crag "pregunta"` la imprime).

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
