"""Agente v6 (multimodal) sin red: entrada, enrutado, memoria multimodal, voz y diagrama."""

import base64
import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from grafos import v6_multimodal as v6
from grafos.v3_memoria import config_hilo
from llm import vision
from llm.vision import DATOS_NO_LEGIBLES, DatosImagen
from tests.falsos_v6 import Buscador, Sintetizador, Transcriptor, modelo, recuperador_wizink, ruta
from tests.test_agent_flow import _llamada

ENTRADA = DatosImagen(tipo="entrada", legible=True, evento="Rock en la Gran Vía", fecha="2026-12-11",
                      hora="21:00", recinto="WiZink Center", ciudad="Madrid", id_pedido="EH-1003",
                      sector_asiento="Pista", precio=38, confianza="alta")
IMAGEN = {"imagen_b64": base64.b64encode(b"png falso").decode(), "imagen_mime": "image/png"}
AUDIO = {"audio_b64": base64.b64encode(b"audio falso").decode(), "audio_formato": "webm"}


class Extractor:
    def __init__(self, datos=ENTRADA):
        self.datos, self.llamadas = datos, []

    def __call__(self, b64, mime, texto):
        self.llamadas.append((b64, mime, texto))
        return self.datos


def _grafo(m, **kwargs):
    kwargs.setdefault("extractor_imagen", Extractor())
    kwargs.setdefault("transcriptor", Transcriptor("transcripción"))
    kwargs.setdefault("sintetizador", Sintetizador())
    kwargs.setdefault("buscador_web", Buscador())
    kwargs.setdefault("recuperador", recuperador_wizink)
    return v6.construir_grafo(m, **kwargs)


def _sistema(mensajes) -> str:
    return mensajes[0].content if isinstance(mensajes[0], SystemMessage) else ""


# --- DatosImagen: estructura validada ------------------------------------------------

def test_datos_imagen_normaliza_formatos():
    d = DatosImagen.model_validate({"tipo": "entrada", "legible": True, "fecha": "11/12/2026", "hora": "21h",
                                    "id_pedido": "Pedido nº eh 1003", "precio": 38})
    assert (d.fecha, d.hora, d.id_pedido, d.avisos) == ("2026-12-11", "21:00", "EH-1003", [])
    assert d.describir() == "entrada · 11/12/2026 21:00 · pedido EH-1003 · 38 €"


def test_datos_imagen_descarta_lo_no_valido_con_aviso():
    d = DatosImagen.model_validate({"tipo": "entrada", "legible": True, "fecha": "31/02/2026",
                                    "hora": "25:99", "id_pedido": "ABC-1", "precio": -5})
    assert d.fecha is None and d.hora is None and d.id_pedido is None and d.precio is None
    assert len(d.avisos) == 4
    with pytest.raises(Exception):
        DatosImagen.model_validate({"tipo": "factura", "legible": True})  # tipo fuera del Literal


def test_extraer_datos_imagen_envia_la_imagen_y_reintenta():
    m = modelo(DatosImagen=[ValueError("json roto"), ENTRADA.model_dump()])
    datos = vision.extraer_datos_imagen("QUJD", "image/png", "¿a qué hora abren?", modelo=m)
    assert datos.id_pedido == "EH-1003"
    _, mensajes = m.recibido_estructurado[-1]
    bloques = mensajes[-1].content
    assert bloques[1]["image_url"]["url"] == "data:image/png;base64,QUJD"


def test_extraer_datos_imagen_sin_exito_devuelve_no_legible():
    m = modelo(DatosImagen=[ValueError("1"), ValueError("2")])
    assert vision.extraer_datos_imagen("QUJD", "image/png", modelo=m) == DATOS_NO_LEGIBLES


# --- Imagen + memoria multimodal ---------------------------------------------------------

def test_imagen_del_turno_1_se_usa_en_el_turno_3_aunque_se_recorte_el_historial(datos_temporales):
    extractor = Extractor()
    chat = [
        _llamada("buscar_informacion", {"pregunta": "apertura de puertas WiZink Center"}, "c1"),
        "Las puertas abren a las 19:00 (2 horas antes de las 21:00).",
        "Hola de nuevo.",
        *[f"respuesta {i}" for i in range(5)],
        "Tu entrada es de Pista y el pedido es EH-1003.",
    ]
    rutas = [ruta("herramientas", "Pide la apertura de puertas de un recinto.")] + \
        [ruta("chat")] * 6 + [ruta("chat", "El dato está en la imagen IMG1.")]
    m = modelo(chat, DecisionRuta=rutas)
    grafo = _grafo(m, extractor_imagen=extractor)

    r1 = v6.enviar(grafo, "a", "¿A qué hora abren puertas?", imagen=IMAGEN)
    assert extractor.llamadas == [(IMAGEN["imagen_b64"], "image/png", "¿A qué hora abren puertas?")]
    assert r1["modalidad"] == "imagen" and r1["ruta"] == "herramientas"
    assert r1["datos_imagen"]["id"] == "IMG1" and r1["datos_imagen"]["id_pedido"] == "EH-1003"
    assert r1["herramientas"] == [{"nombre": "buscar_informacion",
                                   "argumentos": {"pregunta": "apertura de puertas WiZink Center"}}]
    assert r1["respuesta"].startswith("Las puertas abren a las 19:00")
    assert r1["motivo_ruta"] == "Pide la apertura de puertas de un recinto."
    # El agente ve los datos de la imagen en el prompt de sistema
    assert "IMG1 (turno 1): entrada · Rock en la Gran Vía · 11/12/2026 21:00 · WiZink Center, Madrid" \
        in _sistema(m.recibido[0])

    for texto in ["hola", *[f"otra cosa {i}" for i in range(5)]]:
        v6.enviar(grafo, "a", texto)
    r3 = v6.enviar(grafo, "a", "¿En qué sector era mi entrada y cuál es el pedido?")
    assert r3["ruta"] == "chat" and "EH-1003" in r3["respuesta"]

    enviado = m.recibido[-1]
    humanos = [x.text for x in enviado if isinstance(x, HumanMessage)]
    assert not any("[Imagen IMG1" in h for h in humanos)  # el turno 1 ya no cabe en la ventana...
    assert "IMG1 (turno 1)" in _sistema(enviado) and "pedido EH-1003" in _sistema(enviado)  # ...pero sí aquí

    valores = grafo.get_state(config_hilo("a")).values
    assert len(valores["contexto_multimodal"]) == 1
    assert valores["entrada"] == {}  # la imagen en bruto no se guarda en el checkpoint
    assert "[Imagen IMG1 adjunta:" in valores["messages"][0].text
    # el enrutador del último turno también ve la imagen
    _, mensajes_ruta = m.recibido_estructurado[-1]
    assert "IMG1" in mensajes_ruta[0].content


def test_varias_imagenes_y_hilos_aislados(datos_temporales):
    cartel = DatosImagen(tipo="cartel", legible=True, evento="Brisa del Sur", ciudad="Málaga",
                         fecha="2027-07-09", fecha_fin="2027-07-11")
    m = modelo(["vale", "vale", "nada"], DecisionRuta=[ruta("chat")] * 3)
    extractor = Extractor()
    grafo = _grafo(m, extractor_imagen=extractor)
    v6.enviar(grafo, "a", imagen=IMAGEN)
    extractor.datos = cartel
    r = v6.enviar(grafo, "a", "y este cartel", imagen=IMAGEN)
    assert r["datos_imagen"]["id"] == "IMG2"
    assert "09/07/2027 – 11/07/2027" in grafo.get_state(config_hilo("a")).values["contexto_multimodal"][1]["descripcion"]
    v6.enviar(grafo, "b", "¿qué imágenes te he enviado?")
    assert "IMÁGENES ENVIADAS" not in _sistema(m.recibido[-1])
    assert grafo.get_state(config_hilo("b")).values["contexto_multimodal"] == []


def test_imagen_sin_texto_tiene_pregunta_por_defecto(datos_temporales):
    m = modelo(["Es una entrada."], DecisionRuta=[ruta("chat")])
    grafo = _grafo(m)
    v6.enviar(grafo, "a", imagen=IMAGEN)
    primero = grafo.get_state(config_hilo("a")).values["messages"][0].text
    assert primero.startswith("[Imagen IMG1 adjunta:") and primero.endswith("¿Qué me puedes decir de esto?")


# --- Audio: entrada por voz y respuesta en audio -----------------------------------------

def test_nota_de_voz_se_transcribe_y_se_responde_en_audio(datos_temporales):
    transcriptor, sintetizador = Transcriptor("¿Qué conciertos hay en Valencia en diciembre?"), Sintetizador()
    m = modelo([
        _llamada("buscar_eventos", {"ciudad": "Valencia", "categoria": "concierto", "mes": "2026-12"}, "c1"),
        "El más barato es **Jazz** [I1] https://x.org",
    ], DecisionRuta=[ruta("herramientas")])
    grafo = _grafo(m, transcriptor=transcriptor, sintetizador=sintetizador)
    r = v6.enviar(grafo, "voz", audio=AUDIO)
    assert transcriptor.llamadas == [(b"audio falso", "webm")]
    assert r["modalidad"] == "audio" and r["transcripcion"] == "¿Qué conciertos hay en Valencia en diciembre?"
    assert grafo.get_state(config_hilo("voz")).values["messages"][0].text == r["transcripcion"]
    assert sintetizador.textos == ["El más barato es Jazz"]  # sin markdown, citas ni URL
    audio = Path(r["audio_respuesta"])
    assert audio.name == "voz-1.wav" and audio.read_bytes()[:4] == b"RIFF"


def test_texto_no_genera_audio(datos_temporales):
    sintetizador = Sintetizador()
    m = modelo(["hola"], DecisionRuta=[ruta("chat")])
    r = v6.enviar(_grafo(m, sintetizador=sintetizador), "t", "hola")
    assert r["audio_respuesta"] is None and sintetizador.textos == []


def test_fallo_del_tts_no_rompe_el_turno(datos_temporales):
    def roto(texto):
        raise RuntimeError("sin red")
    m = modelo(["hola"], DecisionRuta=[ruta("chat")])
    r = v6.enviar(_grafo(m, sintetizador=roto), "t", audio=AUDIO)
    assert r["respuesta"] == "hola" and r["audio_respuesta"] is None


def test_texto_para_voz():
    informe = ("**Plan Brisa del Sur**\n\nResumen [F1] en https://a.org.\n\n**Cómo llegar**\nTren [F2]."
               "\n\n**Fuentes**\n[F1] A — https://a.org")
    assert v6.texto_para_voz(informe, es_informe=True) == (
        "Plan Brisa del Sur. Resumen en. Te he dejado el plan completo con las fuentes en el chat.")
    assert v6.texto_para_voz("- uno\n- dos") == "uno dos"
    largo = "Frase número uno. " * 200
    assert len(v6.texto_para_voz(largo)) <= v6.MAX_CARACTERES_VOZ and v6.texto_para_voz(largo).endswith(".")


# --- Enrutado --------------------------------------------------------------------------

def test_ruta_chat_no_usa_herramientas(datos_temporales):
    m = modelo(["Puedes devolverlas hasta 48 h antes."], DecisionRuta=[ruta("chat", "Pregunta de políticas.")])
    r = v6.enviar(_grafo(m), "c", "¿Puedo devolver entradas?")
    assert (r["ruta"], r["motivo_ruta"], r["herramientas"]) == ("chat", "Pregunta de políticas.", [])
    assert "En este turno respondes sin herramientas" in _sistema(m.recibido[0])


def test_ruta_investigar_ejecuta_el_subgrafo(datos_temporales):
    plan = {"subpreguntas": [{"pregunta": f"p{i}", "consulta_web": f"q{i}"} for i in range(3)]}
    informe = {"titulo": "Plan", "resumen": "Resumen [F1].", "secciones": [{"titulo": "Viaje", "texto": "Tren [F1]."}],
               "fuentes_usadas": ["F1"]}
    m = modelo([], DecisionRuta=[ruta("investigar", "Necesita viaje, alojamiento y tiempo: varias búsquedas.")],
               PlanInvestigacion=[plan], InformeInvestigacion=[informe])
    buscador = Buscador()
    r = v6.enviar(_grafo(m, buscador_web=buscador), "i", "Hazme un plan para ir al festival")
    assert r["ruta"] == "investigar" and len(buscador.consultas) == 3
    assert r["respuesta"].startswith("**Plan**") and r["fuentes"][0]["url"].startswith("https://")
    assert r["investigacion"]["busquedas"] == 3
    assert m.recibido == []  # no pasó por responder ni por agente


def test_investigacion_por_voz_lee_solo_el_resumen(datos_temporales):
    plan = {"subpreguntas": [{"pregunta": f"p{i}", "consulta_web": f"q{i}"} for i in range(3)]}
    informe = {"titulo": "Plan", "resumen": "Resumen [F1].", "secciones": [{"titulo": "Viaje", "texto": "Tren [F1]."}],
               "fuentes_usadas": ["F1"]}
    sintetizador = Sintetizador()
    m = modelo([], DecisionRuta=[ruta("investigar")], PlanInvestigacion=[plan], InformeInvestigacion=[informe])
    r = v6.enviar(_grafo(m, sintetizador=sintetizador), "iv", audio=AUDIO)
    assert r["audio_respuesta"] and sintetizador.textos == [
        "Plan. Resumen. Te he dejado el plan completo con las fuentes en el chat."]


def test_sin_tavily_investigar_pasa_a_herramientas(datos_temporales, monkeypatch):
    monkeypatch.setattr("grafos.v6_multimodal.settings.tavily_api_key", lambda: None)
    m = modelo(["No puedo buscar en la web."], DecisionRuta=[ruta("investigar", "Plan de viaje.")])
    r = v6.enviar(_grafo(m, buscador_web=None), "s", "Hazme un plan de viaje")
    assert r["ruta"] == "herramientas" and "Sin TAVILY_API_KEY" in r["motivo_ruta"]


def test_enrutador_que_falla_usa_el_agente(datos_temporales):
    m = modelo(["ok"], DecisionRuta=[ValueError("salida no válida")])
    r = v6.enviar(_grafo(m), "f", "hola")
    assert r["ruta"] == "herramientas" and "Enrutador no disponible" in r["motivo_ruta"]


def test_limite_de_pasos(datos_temporales):
    bucle = [_llamada("buscar_eventos", {"ciudad": "Madrid"}, f"c{i}") for i in range(v6.MAX_PASOS + 1)]
    m = modelo(bucle, DecisionRuta=[ruta("herramientas")])
    grafo = _grafo(m)
    r = v6.enviar(grafo, "l", "busca sin parar")
    assert r["respuesta"] == v6.MENSAJE_LIMITE and r["pasos"] == v6.MAX_PASOS
    mensajes = grafo.get_state(config_hilo("l")).values["messages"]
    pedidas = {tc["id"] for x in mensajes if isinstance(x, AIMessage) for tc in x.tool_calls}
    assert pedidas <= {x.tool_call_id for x in mensajes if isinstance(x, ToolMessage)}


def test_buscar_informacion_sin_base_de_datos_devuelve_error(datos_temporales):
    def caido(pregunta, k):
        raise ConnectionError("pgvector apagado")
    m = modelo([_llamada("buscar_informacion", {"pregunta": "puertas"}, "c1"), "No lo sé."],
               DecisionRuta=[ruta("herramientas")])
    grafo = _grafo(m, recuperador=caido)
    v6.enviar(grafo, "db", "¿A qué hora abren?")
    tool = next(x for x in grafo.get_state(config_hilo("db")).values["messages"] if isinstance(x, ToolMessage))
    assert "no disponible" in json.loads(tool.content)["error"]


# --- Diagrama --------------------------------------------------------------------------

def test_diagrama_v6_con_subgrafo_visible(tmp_path, monkeypatch):
    monkeypatch.setattr("grafos.comun.CARPETA_DIAGRAMAS", tmp_path)
    from grafos.comun import guardar_diagrama
    mermaid = guardar_diagrama(_grafo(modelo()), "v6", xray=True).read_text(encoding="utf-8")
    assert "subgraph investigar" in mermaid
    for nodo in ("investigar\\3aplanificar", "investigar\\3abuscar", "investigar\\3aredactar"):
        assert nodo in mermaid
    assert "preparar_entrada --> enrutar" in mermaid
    assert "enrutar -. &nbsp;chat&nbsp; .-> responder" in mermaid
    assert "enrutar -. &nbsp;herramientas&nbsp; .-> agente" in mermaid
    assert "agente -. &nbsp;voz&nbsp; .-> sintetizar_voz" in mermaid
