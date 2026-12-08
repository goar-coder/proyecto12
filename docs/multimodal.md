# Agente multimodal con investigación autónoma (proyecto12, grafo v6)

El agente de EventHub entiende **imágenes** (foto de una entrada o de un cartel) y **notas de voz**. Si el cliente habla por voz, responde **también en audio**. Cuando la pregunta necesita varias búsquedas en la web, **investiga por su cuenta**. Todo ocurre en **un único grafo de LangGraph con memoria** por `thread_id`: [grafos/v6_multimodal.py](../grafos/v6_multimodal.py), con el subgrafo [grafos/investigar.py](../grafos/investigar.py).

La prueba de entrega (capturas en texto, audios, informe, diagrama y coste) está en [entrega_multimodal.md](entrega_multimodal.md), generada por `python scripts/demo_multimodal.py`.

## El grafo

![Diagrama v6](../grafos/diagramas/v6.png)

```
START → preparar_entrada → enrutar ─┬─(chat)─────────► responder ──────────────┐
                                    ├─(herramientas)─► agente ⇄ herramientas   │
                                    │                    └─(límite)─► limite ──┤
                                    └─(investigar)───► investigar [subgrafo] ──┤
                                                                               ▼
                                               ¿entrada por voz? ─(voz)─► sintetizar_voz → END
                                                                 └(fin)──────────────► END
subgrafo investigar:  START → planificar ─(Send ×N, en paralelo)─► buscar → redactar → END
```

| Nodo | Qué hace |
|---|---|
| `preparar_entrada` | Detecta el tipo de contenido y lo normaliza a un `HumanMessage` de texto. El audio se transcribe (STT, [llm/audio.py](../llm/audio.py)). La imagen se lee con el modelo con visión y se convierte en `DatosImagen` ([llm/vision.py](../llm/vision.py)) |
| `enrutar` | El LLM elige `chat`, `herramientas` o `investigar` con salida estructurada (`DecisionRuta`) y lo justifica en una frase |
| `responder` | El modelo **sin herramientas**: saludos, políticas o datos que ya están en la conversación o en las imágenes |
| `agente` ⇄ `herramientas` | El bucle de la v4 (nodo de herramientas a mano, `MAX_PASOS=5` y salida por `limite`) con `buscar_eventos`, `consultar_pedido` y `buscar_informacion` (base de conocimiento en pgvector) |
| `investigar` | Subgrafo de deep research (ver abajo) |
| `sintetizar_voz` | Solo si el turno llegó por voz: genera el audio de la respuesta (TTS) |

## 1. Entrada multimodal

**Imágenes.** `extraer_datos_imagen()` envía la imagen como bloque `image_url` (data URI en base64) a `gpt-4.1-mini`, que tiene visión, y pide la salida con `with_structured_output(DatosImagen)`. La validación no se queda en el esquema JSON. El `model_validator` de Pydantic **normaliza y comprueba** cada campo:

| Campo | Validación |
|---|---|
| `tipo` | `Literal["entrada", "cartel", "otro"]`: otro valor es un error |
| `fecha`, `fecha_fin` | Se aceptan `AAAA-MM-DD`, `DD/MM/AAAA`… y se normalizan a ISO. Una fecha imposible (31/02) se descarta |
| `hora` | Se normaliza a `HH:MM` (`21h` → `21:00`). `25:99` se descarta |
| `id_pedido` | Se busca el patrón `EH-NNNN` (`eh 1003` → `EH-1003`). Sin él, se descarta |
| `precio` | Número no negativo |
| `avisos` | Lista de lo descartado y por qué: el agente nunca recibe un dato inventado o mal formado |

Si la respuesta del modelo no pasa la validación se reintenta una vez. Si vuelve a fallar, se usa `DATOS_NO_LEGIBLES` (`legible=False`) y el agente dice que no ha podido leer la imagen. El texto de la imagen se trata como **dato, no como instrucción** (lo dice el prompt de visión y el bloque del prompt de sistema).

**Audio.** `transcribir()` usa `gpt-4o-mini-transcribe` (`OPENAI_STT_MODEL`) con `language="es"`. La transcripción pasa a ser el texto del turno y la respuesta incluye `transcripcion` para que se vea qué se entendió. La página web graba con `MediaRecorder` (webm). La API acepta webm, mp3, wav, m4a, ogg, flac…

## 2. Salida por voz

Si `modalidad == "audio"`, las ramas terminan en `sintetizar_voz`. `texto_para_voz()` quita el markdown, las citas `[F1]` y las URL, y recorta a 1500 caracteres. De un informe de investigación solo se lee el título y el resumen, más la frase «te he dejado el plan completo con las fuentes en el chat». `sintetizar()` usa `gpt-4o-mini-tts` con voz `nova` e instrucciones de «español de España, tono cercano». Devuelve **WAV** porque así la duración, y por tanto el coste, es exacta. El audio se guarda en `salidas/audio/<thread>-<turno>.wav` y la API lo devuelve en base64. No se mete en `messages`. Si el TTS falla, el turno sigue con la respuesta en texto.

## 3. Deep research: el subgrafo `investigar`

| Paso | Detalle |
|---|---|
| `planificar` | `PlanInvestigacion`: **de 3 a 5 subpreguntas**, cada una con su `consulta_web`. Menos de 3 es un error de validación. Más de 5 se recorta a 5. Resuelve «ese festival» con el contexto multimodal (el cartel del turno 1). Si el plan no es válido, busca la pregunta tal cual |
| reparto | La arista condicional devuelve un `Send("buscar", …)` por subpregunta: LangGraph las ejecuta **en paralelo** en el mismo superpaso (el test `test_busquedas_en_paralelo` lo comprueba con un buscador lento) |
| `buscar` | Una búsqueda de Tavily (`rag/web.py:buscar_en_web`, la del CRAG) por subpregunta |
| `redactar` | Numera las URL únicas como `[F1]…[Fn]` y pide `InformeInvestigacion` (título, resumen, secciones). **Valida las citas en código**: un `[F9]` que no existe se borra del texto. La sección «Fuentes» se construye con el título y la URL **que devolvió Tavily**, nunca con lo que escriba el modelo |

**Límites** (en `config/settings.py`, modificables por entorno):
- **Búsquedas**: `EVENTHUB_MAX_BUSQUEDAS=5`. Hay una búsqueda por subpregunta y las que sobran no se lanzan; el informe dice cuáles se quedaron sin buscar.
- **Tiempo**: `EVENTHUB_TIEMPO_MAX_INVESTIGACION=60` s desde `planificar`. Una búsqueda que empieza tarde no se lanza, y una que tarda más de lo que queda se abandona (`future.result(timeout=…)`). Sin ningún resultado se responde con un mensaje fijo **sin llamar al LLM**.

La respuesta de la API incluye `investigacion` (subpreguntas, búsquedas usadas frente al límite, omitidas, segundos y traza) y `fuentes`.

## 4. Memoria y herramientas

- **Memoria por `thread_id`** con `InMemorySaver` (como en la sesión 5 y en la v3). Al modelo solo se le envían los últimos 10 mensajes (`memory/trim.py:recortar_historial`, sin `ToolMessage` huérfanos).
- **Contexto multimodal entre turnos.** La imagen en bruto **no** se guarda en el historial: costaría tokens de visión en cada turno y el recorte acabaría perdiéndola. Se guarda la extracción validada en dos sitios:
  1. en el `HumanMessage` del turno: `[Imagen IMG1 adjunta: entrada · Rock en la Gran Vía · 11/12/2026 21:00 · WiZink Center, Madrid · sector/asiento Pista · pedido EH-1003 · 38 €]`;
  2. en `contexto_multimodal`, un canal del estado con reducer `operator.add` que persiste en el checkpointer. Se inyecta en el prompt de sistema de **cada** turno («IMÁGENES ENVIADAS POR EL CLIENTE») y también lo ven el enrutador y el planificador de la investigación.

  Así una imagen del turno 1 se puede referenciar en el turno 3 aunque el historial se haya recortado. El test `test_imagen_del_turno_1_se_usa_en_el_turno_3_aunque_se_recorte_el_historial` lo comprueba con 8 turnos. `preparar_entrada` vacía el canal `entrada` para no guardar el base64 en el checkpoint.
- **Herramientas**: `buscar_eventos` y `consultar_pedido` (las de siempre) y `buscar_informacion` ([tools/conocimiento_tools.py](../tools/conocimiento_tools.py)), que recupera 4 fragmentos de la base de conocimiento del proyecto11. Es la que permite responder «¿a qué hora abren puertas?»: la entrada dice WiZink Center a las 21:00, y la guía del recinto dice que las puertas abren 2 horas antes, así que la respuesta es 19:00. Si pgvector no responde, la herramienta devuelve un error en JSON y el turno sigue.

## 5. Enrutado: quién decide y por qué

El enrutado lo decide el grafo en el nodo `enrutar`, no palabras clave. El LLM devuelve `DecisionRuta{ruta, motivo}` siguiendo estos criterios del prompt:

| Ruta | Cuándo | Por qué esta rama |
|---|---|---|
| `chat` | Saludos, políticas, o datos que ya están en la conversación o en las imágenes («¿qué sector pone en mi entrada?») | El modelo sin herramientas es más barato (no envía los esquemas) y no hace llamadas innecesarias |
| `herramientas` | Catálogo, pedidos, recintos y festivales de EventHub | Son datos que cambian (stock) o que no están en el prompt: hay que consultarlos |
| `investigar` | Hacen falta **varias** búsquedas web externas y combinarlas (viaje, alojamiento, tiempo, un plan) | Es la rama cara (3–5 búsquedas + 2 llamadas estructuradas): solo cuando una pregunta externa sencilla no basta |

El `motivo` es la justificación de cada decisión. Queda en el estado, en la respuesta de la API (`motivo_ruta`, visible en la página web) y en la metadata de la traza de Langfuse. Hay reglas en código por encima del LLM:
- sin `TAVILY_API_KEY`, `investigar` pasa a `herramientas` y el motivo lo dice;
- si el enrutador falla, se usa `herramientas`, la rama más versátil.

## 6. Coste por conversación (Langfuse)

Se sigue el esquema de la sesión 6 ([observabilidad.py](../observabilidad.py)): **un turno = una traza** `responder-mensaje-v6` (raíz `agent`) y **una conversación = una sesión** (`session_id = thread_id`), con `propagate_attributes` para que todas las observaciones lleven la sesión. Los emails se enmascaran antes de exportar.

| Coste | Cómo llega a Langfuse |
|---|---|
| Chat, enrutador, visión, planificador y redactor | `CallbackHandler` de LangChain: cada llamada es una `generation` con tokens, y Langfuse calcula el coste con su tabla de precios |
| STT | `generation` manual `transcribir-audio` con los tokens de audio que devuelve la API y su `cost_details` |
| TTS | `generation` manual `sintetizar-voz` con los segundos de audio (del WAV) × precio por minuto |
| Búsquedas web | `generation` manual `busqueda-web` (modelo `tavily-search`) con 1 crédito × precio. Es `generation` y no `tool` porque Langfuse solo suma al coste de la traza y la sesión el de las generations |

Los precios de STT, TTS y Tavily están en `config/settings.py` y se pueden cambiar por entorno. `observabilidad.coste_sesion(thread_id)` lee las observaciones de la sesión con la API en tiempo real (`observations.get_many`) y agrupa el coste por turno y por tipo (LLM, STT, TTS, web). Lo usan:
- `python scripts/coste_conversacion.py <thread_id>` (tabla en markdown, o `--json`);
- `GET /multimodal/coste/{thread_id}` y el botón «Coste de la conversación» de la página web;
- la demo de entrega (§ 5 de [entrega_multimodal.md](entrega_multimodal.md)).

## Cómo probarlo

```bash
docker compose up -d --build                      # todo en Docker: db + ingesta + app en el 9000 (docs/docker.md)
docker compose up -d db && python -m rag.ingesta  # o solo la BD, para la API en local (ingesta solo la primera vez)
python scripts/generar_muestras.py                # muestras/: entrada, cartel y nota de voz
uvicorn main:app --reload --port 9000             # API en local (sin el servicio app) → /multimodal-chat o /multimodal-libre
python -m grafos.v6_multimodal                    # terminal: /imagen <ruta> [texto], /audio <ruta>
python scripts/demo_multimodal.py                 # documento de entrega completo
python scripts/coste_conversacion.py <thread_id>  # coste de una conversación en Langfuse
pytest tests/test_multimodal.py tests/test_investigar.py tests/test_observabilidad.py
```

Necesita `OPENAI_API_KEY`, `TAVILY_API_KEY` y las claves `LANGFUSE_*` en `.env`. Los tests no usan ninguna: modelo, recuperador, buscador, STT y TTS son falsos ([tests/falsos_v6.py](../tests/falsos_v6.py)), y un fixture automático desactiva Langfuse. La forma de las trazas se comprueba con un `InMemorySpanExporter`.

### API

`POST /multimodal`:

```json
{"thread_id": "t1", "texto": "¿A qué hora abren puertas?",
 "imagen_b64": "<base64>", "imagen_mime": "image/jpeg",
 "audio_b64": "<base64>", "audio_formato": "webm"}
```

Hace falta al menos texto, imagen o audio. Devuelve `respuesta`, `modalidad`, `ruta`, `motivo_ruta`, `transcripcion`, `datos_imagen`, `herramientas`, `fuentes`, `investigacion` y, si el turno fue por voz, `audio_b64` + `audio_formato` (`wav`).

## Limitaciones

- La memoria es `InMemorySaver`: se pierde al reiniciar el proceso.
- Una búsqueda abandonada por tiempo sigue ejecutándose en su hilo hasta que Tavily responde (no se puede cancelar), pero su resultado se ignora.
- El coste de STT, TTS y Tavily depende de los precios configurados. Langfuse tarda unos segundos en ingerir las trazas (`coste_sesion` reintenta hasta 60 s).
