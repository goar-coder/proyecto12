# Entrega proyecto12: agente multimodal con investigación autónoma (grafo v6)

Generado con `python scripts/demo_multimodal.py` el 08/12/2026 11:58. Modelo de chat y visión `gpt-6-luna`, STT `gpt-4o-mini-transcribe`, TTS `gpt-4o-mini-tts`, búsqueda web Tavily. Cada conversación es una sesión de Langfuse (`session_id` = `thread_id`).

Diseño y justificación: [multimodal.md](multimodal.md).

## 1. Diagrama del grafo (con el subgrafo `investigar` visible)

![Diagrama v6](../entrega/proyecto12/diagrama_v6.png)

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	preparar_entrada(preparar_entrada)
	enrutar(enrutar)
	responder(responder)
	agente(agente)
	herramientas(herramientas)
	limite(limite)
	sintetizar_voz(sintetizar_voz)
	__end__([<p>__end__</p>]):::last
	__start__ --> preparar_entrada;
	agente -. &nbsp;fin&nbsp; .-> __end__;
	agente -. &nbsp;usar_herramientas&nbsp; .-> herramientas;
	agente -. &nbsp;limite_alcanzado&nbsp; .-> limite;
	agente -. &nbsp;voz&nbsp; .-> sintetizar_voz;
	enrutar -. &nbsp;herramientas&nbsp; .-> agente;
	enrutar -.-> investigar\3aplanificar;
	enrutar -. &nbsp;chat&nbsp; .-> responder;
	herramientas --> agente;
	investigar\3aredactar -. &nbsp;fin&nbsp; .-> __end__;
	investigar\3aredactar -. &nbsp;voz&nbsp; .-> sintetizar_voz;
	limite -. &nbsp;fin&nbsp; .-> __end__;
	limite -. &nbsp;voz&nbsp; .-> sintetizar_voz;
	preparar_entrada --> enrutar;
	responder -. &nbsp;fin&nbsp; .-> __end__;
	responder -. &nbsp;voz&nbsp; .-> sintetizar_voz;
	sintetizar_voz --> __end__;
	subgraph investigar
	investigar\3aplanificar(planificar)
	investigar\3abuscar(buscar)
	investigar\3aredactar(redactar)
	investigar\3abuscar --> investigar\3aredactar;
	investigar\3aplanificar -.-> investigar\3abuscar;
	investigar\3aplanificar -.-> investigar\3aredactar;
	end
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc

```

## 2. Foto de una entrada y preguntas de seguimiento (memoria multimodal)

**Usuario** (`demo-entrada-20261208-115816`): ![entrada_EH-1003.jpg](../entrega/proyecto12/entrada_EH-1003.jpg) ¿A qué hora abren puertas?

*Datos extraídos de la imagen (IMG1, estructura `DatosImagen` validada):*
```json
{
  "id": "IMG1",
  "tipo": "entrada",
  "legible": true,
  "evento": "Rock en la Gran Vía",
  "fecha": "2026-12-11",
  "fecha_fin": null,
  "hora": "21:00",
  "recinto": "WiZink Center",
  "ciudad": "Madrid",
  "id_pedido": "EH-1003",
  "sector_asiento": "PISTA; Libre (de pie)",
  "precio": 38.0,
  "resumen": "Entrada para Rock en la Gran Vía el 11 de diciembre de 2026 a las 21:00, en el WiZink Center de Madrid.",
  "confianza": "alta",
  "avisos": []
}
```

*Ruta:* **herramientas** — Necesita consultar el horario de apertura de puertas del evento Rock en la Gran Vía.

*Herramientas:* `buscar_informacion({"pregunta": "¿A qué hora abren las puertas del WiZink Center para Rock en la Gran Vía el 11/12/2026?"})`

**Asistente:**

> Las puertas del WiZink Center abren 2 horas antes del concierto. Como tu entrada indica que empieza a las 21:00, abren a las **19:00**.

**Usuario** (`demo-entrada-20261208-115816`): ¿Qué otros conciertos hay en Madrid ese mes?

*Ruta:* **herramientas** — Necesita consultar el catálogo de EventHub para saber qué otros conciertos hay en Madrid en diciembre de 2026.

*Herramientas:* `buscar_eventos({"ciudad": "Madrid", "categoria": "concierto", "mes": "2026-12"})`

**Asistente:**

> En Madrid, en diciembre de 2026, hay estos otros conciertos:
>
> - **Coros de Navidad en el Retiro** — 19 de diciembre, 19:00; **25 €**; 80 entradas disponibles.
> - **Sinfonía de Invierno** — 27 de diciembre, 20:00; **55 €**; agotado.

**Usuario** (`demo-entrada-20261208-115816`): ¿En qué sector era mi entrada y cuál es su número de pedido?

*Ruta:* **chat** — El sector y el número de pedido aparecen en la entrada de la imagen enviada: PISTA y EH-1003.

**Asistente:**

> Tu entrada es para **Pista (libre, de pie)**. El número de pedido es **EH-1003**.

**Usuario** (`demo-entrada-20261208-115816`): ¿Ese pedido está pagado? Mi email es ana.gomez@example.com

*Ruta:* **herramientas** — Hay que consultar en EventHub el estado del pedido EH-1003 para confirmar si está pagado.

*Herramientas:* `consultar_pedido({"id_pedido": "EH-1003", "email": "ana.gomez@example.com"})`

**Asistente:**

> Sí, el pedido **EH-1003** figura como **pagado**.

Estado guardado del hilo (la imagen se conserva como datos validados, no en bruto):

```text
get_state(thread_id='demo-entrada-20261208-115816')
  mensajes guardados: 14
  contexto multimodal: 1 imágenes
    IMG1 (turno 1): entrada · Rock en la Gran Vía · 11/12/2026 21:00 · WiZink Center, Madrid · sector/asiento PISTA; Libre (de pie) · pedido EH-1003 · 38 €
  [1] human: ¿A qué hora abren puertas?
[Imagen IMG1 adjunta: entrada · Rock en la Gran Vía · 11/12/2026 21:00 · WiZink Center, Madrid · sector/asiento PISTA; Libre (de pie) · pedido EH-1003 · 38 €]
  [2] ai (tool_calls): buscar_informacion({"pregunta": "¿A qué hora abren las puertas del WiZink Center para Rock en la Gran Vía el 11/12/2026?"})
  [3] tool [buscar_informacion]: [{"fuente": "recinto_wizink_center.md › Horarios", "contenido": "Guía del recinto WiZink Center (Madrid) — Horarios\nLas puertas abren 2 horas antes del inicio del concierto. El acceso a pista se cier
  [4] ai: Las puertas del WiZink Center abren 2 horas antes del concierto. Como tu entrada indica que empieza a las 21:00, abren a las **19:00**.
  [5] human: ¿Qué otros conciertos hay en Madrid ese mes?
  [6] ai (tool_calls): buscar_eventos({"ciudad": "Madrid", "categoria": "concierto", "mes": "2026-12"})
  [7] tool [buscar_eventos]: [{"id": "EV013", "nombre": "Rock en la Gran Vía", "ciudad": "Madrid", "categoria": "concierto", "fecha": "2026-12-11T21:00:00", "precio": 38.0, "disponibles": 150}, {"id": "EV014", "nombre": "Coros de
  [8] ai: En Madrid, en diciembre de 2026, hay estos otros conciertos:

- **Coros de Navidad en el Retiro** — 19 de diciembre, 19:00; **25 €**; 80 entradas disponibles.
- **Sinfonía de Invierno** — 27 de diciembre, 20:00; **55 €**; agotado.
  [9] human: ¿En qué sector era mi entrada y cuál es su número de pedido?
  [10] ai: Tu entrada es para **Pista (libre, de pie)**. El número de pedido es **EH-1003**.
  [11] human: ¿Ese pedido está pagado? Mi email es ana.gomez@example.com
  [12] ai (tool_calls): consultar_pedido({"id_pedido": "EH-1003", "email": "ana.gomez@example.com"})
  [13] tool [consultar_pedido]: {"encontrado": true, "id_pedido": "EH-1003", "id_evento": "EV013", "cantidad": 1, "estado": "pagado", "fecha_compra": "2026-09-30T09:45:00"}
  [14] ai: Sí, el pedido **EH-1003** figura como **pagado**.
```

## 3. Nota de voz con respuesta en audio

**Usuario** (`demo-voz-20261208-115816`): 🎤 nota de voz [`nota_voz.wav`](../entrega/proyecto12/nota_voz.wav)

*Transcripción (STT, `gpt-4o-mini-transcribe`):* «Hola, ¿qué conciertos hay en Valencia en diciembre? ¿Y cuál es el más barato?»

*Ruta:* **herramientas** — Necesita consultar el catálogo de conciertos en Valencia en diciembre y comparar sus precios para encontrar el más barato.

*Herramientas:* `buscar_eventos({"ciudad": "Valencia", "categoria": "concierto", "mes": "2026-12"})`

**Asistente:**

> En Valencia en diciembre hay estos conciertos:
>
> - **Noche de Rock en el Turia** — 5 de diciembre, 21:00 — **35 €**
> - **Jazz al Atardecer** — 12 de diciembre, 19:30 — **22,50 €**
>
> El más barato es **Jazz al Atardecer**, a **22,50 €**.

*Respuesta en audio (TTS, `gpt-4o-mini-tts`, voz `nova`):* [`audio/demo-voz-20261208-115816-1.wav`](../entrega/proyecto12/audio/demo-voz-20261208-115816-1.wav)

## 4. Deep research: plan para ir al festival del cartel

**Usuario** (`demo-investigar-20261208-115816`): ![cartel_brisa_del_sur.png](../entrega/proyecto12/cartel_brisa_del_sur.png) Mira este cartel

*Datos extraídos de la imagen (IMG1, estructura `DatosImagen` validada):*
```json
{
  "id": "IMG1",
  "tipo": "cartel",
  "legible": true,
  "evento": "Festival Brisa del Sur",
  "fecha": "2027-07-09",
  "fecha_fin": "2027-07-11",
  "hora": null,
  "recinto": null,
  "ciudad": "Málaga",
  "id_pedido": null,
  "sector_asiento": null,
  "precio": null,
  "resumen": "Cartel del Festival Brisa del Sur en Málaga, del 9 al 11 de julio de 2027. Indica abono de 3 días por 110 € y entrada de día por 50 €.",
  "confianza": "alta",
  "avisos": []
}
```

*Ruta:* **chat** — El cartel ya indica que el Festival Brisa del Sur será del 9 al 11 de julio de 2027 en Málaga.

**Asistente:**

> Veo el cartel del Festival Brisa del Sur: se celebra del 9 al 11 de julio de 2027 en Málaga.

**Usuario** (`demo-investigar-20261208-115816`): ¿Qué incluye el abono y se puede acampar?

*Ruta:* **herramientas** — Necesita información del Festival Brisa del Sur sobre qué incluye el abono y si se permite acampar.

*Herramientas:* `buscar_informacion({"pregunta": "Festival Brisa del Sur: ¿qué incluye el abono y se puede acampar? Cartel: Málaga, 9–11 de julio de 2027."})`

**Asistente:**

> El abono es válido para los tres días y cuesta 110 €. La información disponible no especifica qué servicios o prestaciones incluye.
>
> Sí, hay zona de acampada, pero se reserva aparte: cuesta 25 € por persona para los tres días. Solo pueden acampar mayores de 18 años con abono de 3 días.

**Usuario** (`demo-investigar-20261208-115816`): Quiero ir a ese festival. Hazme un plan con cómo llegar desde Valencia, dónde dormir cerca y qué llevar según el tiempo previsto.

*Ruta:* **investigar** — Pide combinar información externa sobre cómo viajar de Valencia a Málaga, alojamiento cercano y previsión meteorológica para el Festival Brisa del Sur.

*Investigación:* 3 subpreguntas, **3 búsquedas** (límite 5, tiempo máximo 60 s), 1.7 s.

```text
1. ¿Cuáles son las opciones para llegar desde Valencia al Festival Brisa del Sur en Málaga del 9 al 11 de julio de 2027 y cuánto duran?
2. ¿Qué alojamientos hay cerca del Festival Brisa del Sur en Málaga para las fechas del 9 al 11 de julio de 2027?
3. ¿Qué tiempo suele hacer en Málaga en julio y qué conviene llevar al Festival Brisa del Sur del 9 al 11 de julio de 2027?

planificar: 3 subpreguntas
límites: 5 búsquedas, 60 s
buscar[1] «cómo llegar de Valencia a Málaga tren autobús avión coche duración Festival Brisa del Sur 9 11 julio 2027»: 3 resultados
buscar[2] «alojamiento cerca del Festival Brisa del Sur Málaga 9 11 julio 2027 hoteles hostales apartamentos»: 3 resultados
buscar[3] «clima habitual Málaga julio temperaturas lluvia qué ropa llevar Festival Brisa del Sur 9 11 julio 2027»: 3 resultados
redactar: 7 fuentes citadas de 9
```

**Asistente:**

> **Plan para el Festival Brisa del Sur en Málaga**
>
> Desde Valencia, puedes viajar en autobús directo o considerar el avión; las duraciones y tarifas son orientativas, así que conviene comprobar horarios antes de reservar [F1][F2]. Para dormir, Huelin ofrece apartamentos cerca del mar; en julio, lo habitual es calor y tiempo seco, no una previsión específica para 2027 [F5][F7][F9].
>
> **Cómo llegar desde Valencia**
> El autobús directo recorre unos 468 km: el trayecto medio figura como 11 h 30 min y el más rápido como 9 h 44 min [F2][F3]. Como alternativa, la fuente estima unas 2 h 57 min en avión y tarifas de 26–165 €; comprueba horarios y precios para tus fechas, ya que son datos orientativos [F1].
>
> **Dónde dormir**
> Considera Huelin: los apartamentos descritos están junto al mar y ofrecen apartamentos completos, piscina en la azotea y parking [F5]. El Puerto de Málaga está conectado con el centro y otras zonas; revisa el transporte o el taxi según los horarios [F5]. Se recomienda reservar con antelación por la mayor demanda durante festivales, pero las fuentes no confirman disponibilidad ni precios para julio de 2027 [F6].
>
> **Tiempo y qué llevar**
> No hay una previsión fiable disponible para julio de 2027; como referencia climática, julio suele tener máximas medias de 30,5 °C y mínimas nocturnas de 20,5 °C, con calor y tiempo muy seco [F7]. Lleva ropa transpirable, sombrero, protector solar, gafas de sol, agua, bañador y calzado cómodo; planifica buscar sombra en las horas de más calor [F7].
>
> _Investigación: 3 subpreguntas, 3 búsquedas web (límite 5), 1.7 s._
>
> **Fuentes**
> [F1] De Málaga a Valencia desde $32: 6 maneras de viajar en tren, avion, bus, coche o ferry — https://1map.com/es-es/routes/es-malaga_to_es-valencia
> [F2] Autobus Valencia Málaga | Horarios de Bus — https://www.virail.co/bus-valencia-malaga
> [F3] Autobus Valencia Málaga | Horarios de Bus — https://www.virail.cl/bus-valencia-malaga
> [F5] Brisa Festival Málaga 2026 | Fechas, cartel y alojamiento cerca del mar — https://huelinapartamentos.com/huelin-apartamentos/eventos-malaga/brisa-festival
> [F6] Eventos Málaga - Huelin Apartamentos Málaga — https://huelinapartamentos.com/huelin-apartamentos/eventos-malaga
> [F7] Malaga in July 2027: Events & Festivals — https://www.guidetomalaga.com/events-in-malaga/whats-on-this-month-in-malaga/events-in-malaga-in-july
> [F9] Tiempo de Málaga en julio 2027 | Tiempo3.com — https://www.tiempo3.com/amp/europe/spain/andalucia/malaga?page=month&month=July

## 5. Coste por conversación (Langfuse)

LLM incluye el chat, el enrutador, la visión y el planificador/redactor de la investigación (Langfuse calcula su coste por tokens). STT, TTS y Web se registran a mano con `cost_details` (precios en `config/settings.py`).

**Coste de la conversación `demo-entrada-20261208-115816` (Langfuse):**

| Turno | Modalidad | Ruta | LLM | STT | TTS | Web | Total |
|---|---|---|---|---|---|---|---|
| 1 | imagen | herramientas | $0.00080 | $0.00000 | $0.00000 | $0.00000 | $0.00080 |
| 2 | texto | herramientas | $0.00027 | $0.00000 | $0.00000 | $0.00000 | $0.00027 |
| 3 | texto | chat | $0.00033 | $0.00000 | $0.00000 | $0.00000 | $0.00033 |
| 4 | texto | herramientas | $0.00035 | $0.00000 | $0.00000 | $0.00000 | $0.00035 |
| **Total** | | | **$0.00175** | **$0.00000** | **$0.00000** | **$0.00000** | **$0.00175** |

Sesión en Langfuse: https://cloud.langfuse.com/project/cmwpfo8yx02ozad0e7jl98p8j/sessions/demo-entrada-20261208-115816

**Coste de la conversación `demo-voz-20261208-115816` (Langfuse):**

| Turno | Modalidad | Ruta | LLM | STT | TTS | Web | Total |
|---|---|---|---|---|---|---|---|
| 1 | audio | herramientas | $0.00036 | $0.00027 | $0.00485 | $0.00000 | $0.00548 |
| **Total** | | | **$0.00036** | **$0.00027** | **$0.00485** | **$0.00000** | **$0.00548** |

Sesión en Langfuse: https://cloud.langfuse.com/project/cmwpfo8yx02ozad0e7jl98p8j/sessions/demo-voz-20261208-115816

**Coste de la conversación `demo-investigar-20261208-115816` (Langfuse):**

| Turno | Modalidad | Ruta | LLM | STT | TTS | Web | Total |
|---|---|---|---|---|---|---|---|
| 1 | imagen | chat | $0.00055 | $0.00000 | $0.00000 | $0.00000 | $0.00055 |
| 2 | texto | herramientas | $0.00046 | $0.00000 | $0.00000 | $0.00000 | $0.00046 |
| 3 | texto | investigar | $0.00141 | $0.00000 | $0.00000 | $0.02400 | $0.02541 |
| **Total** | | | **$0.00242** | **$0.00000** | **$0.00000** | **$0.02400** | **$0.02642** |

Sesión en Langfuse: https://cloud.langfuse.com/project/cmwpfo8yx02ozad0e7jl98p8j/sessions/demo-investigar-20261208-115816

## Conversaciones

Se grabó un vídeo de las 4 conversaciones. Están en [Conversaciones/](Conversaciones/):

- [Conversacion 1.mp4](<Conversaciones/Conversacion 1.mp4>)
- [Conversacion 2.mp4](<Conversaciones/Conversacion 2.mp4>)
- [Conversacion 3.mp4](<Conversaciones/Conversacion 3.mp4>)
- [Conversacion 4.mp4](<Conversaciones/Conversacion 4.mp4>)
