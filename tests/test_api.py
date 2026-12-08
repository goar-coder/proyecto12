from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

import main
from llm import agent as agente_mod
from tests.test_agent_flow import ModeloGuionizado, _llamada


def test_pagina_de_prueba_y_error_sin_api_key(monkeypatch):
    monkeypatch.setattr("api.routes.openai_api_key", lambda: None)
    cliente = TestClient(main.app)
    r = cliente.get("/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "/chat/confirmar" in r.text
    r = cliente.post("/chat", json={"thread_id": "x", "mensaje": "hola"})
    assert r.status_code == 503 and "OPENAI_API_KEY" in r.json()["detail"]


def test_pagina_chat_libre_sin_mensajes_de_ejemplo():
    r = TestClient(main.app).get("/chat-libre")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "/chat/confirmar" in r.text
    assert "EH-1001" not in r.text and "SUGERENCIAS" not in r.text


def test_chat_pendiente_y_confirmar(datos_temporales, monkeypatch):
    monkeypatch.setattr("api.routes.openai_api_key", lambda: "sk-test")
    ag = agente_mod.construir_agente(ModeloGuionizado(messages=iter([
        _llamada("reservar_entradas", {"id_evento": "EV004", "cantidad": 3}, "c1"),
        AIMessage("Listo."),
    ])))
    monkeypatch.setattr(agente_mod, "obtener_agente", lambda: ag)
    cliente = TestClient(main.app)

    assert cliente.get("/health").json() == {"status": "ok"}
    assert cliente.post("/chat/confirmar", json={"thread_id": "api1", "aprobar": True}).status_code == 409

    r = cliente.post("/chat", json={"thread_id": "api1", "mensaje": "reserva 3 de EV004"}).json()
    assert r["estado"] == "pendiente_confirmacion"
    assert r["accion"] == "reservar_entradas" and r["argumentos"] == {"id_evento": "EV004", "cantidad": 3}

    assert cliente.post("/chat", json={"thread_id": "api1", "mensaje": "otra cosa"}).status_code == 409

    r = cliente.post("/chat/confirmar", json={"thread_id": "api1", "aprobar": True}).json()
    assert r["respuesta"] == "Listo."
    # La herramienta aprobada se ejecuta en la reanudación
    assert r["herramientas"] == [{"nombre": "reservar_entradas", "argumentos": {"id_evento": "EV004", "cantidad": 3}}]


# --- Proyecto12: agente multimodal (v6) --------------------------------------------------

import base64  # noqa: E402

from grafos import v6_multimodal  # noqa: E402
from tests.falsos_v6 import Buscador, Sintetizador, Transcriptor, modelo, ruta  # noqa: E402


def test_pagina_multimodal_y_muestras():
    cliente = TestClient(main.app)
    r = cliente.get("/multimodal-chat")
    assert r.status_code == 200 and "/multimodal" in r.text and "MediaRecorder" in r.text
    assert cliente.get("/muestras/..%2Fmain.py").status_code == 404
    assert cliente.get("/muestras/no_existe.png").status_code == 404


def test_pagina_multimodal_libre_con_guion():
    r = TestClient(main.app).get("/multimodal-libre")
    assert r.status_code == 200 and "/multimodal" in r.text
    assert "GUION" in r.text and "Subir audio" in r.text and "SUGERENCIAS" not in r.text
    for archivo in ("entrada_EH-1003.jpg", "nota_voz.wav", "cartel_brisa_del_sur.png"):
        assert archivo in r.text


def test_multimodal_valida_la_entrada(monkeypatch):
    monkeypatch.setattr("api.routes.openai_api_key", lambda: "sk-test")
    cliente = TestClient(main.app)
    assert cliente.post("/multimodal", json={"thread_id": "x"}).status_code == 422
    assert cliente.post("/multimodal", json={"thread_id": "x", "imagen_b64": "QQ=="}).status_code == 422
    assert cliente.post("/multimodal", json={"thread_id": "x", "audio_b64": "QQ==", "audio_formato": "exe"}).status_code == 422


def test_multimodal_voz_devuelve_audio(datos_temporales, monkeypatch):
    monkeypatch.setattr("api.routes.openai_api_key", lambda: "sk-test")
    grafo = v6_multimodal.construir_grafo(
        modelo(["Hay 4 conciertos."], DecisionRuta=[ruta("chat", "Saludo.")]),
        transcriptor=Transcriptor("hola"), sintetizador=Sintetizador(), buscador_web=Buscador(),
        extractor_imagen=lambda *a: None, recuperador=lambda *a: [])
    monkeypatch.setattr(v6_multimodal, "obtener_grafo", lambda: grafo)
    r = TestClient(main.app).post("/multimodal", json={
        "thread_id": "api-voz", "audio_b64": base64.b64encode(b"x").decode(), "audio_formato": "WEBM"})
    assert r.status_code == 200, r.text
    datos = r.json()
    assert (datos["modalidad"], datos["ruta"], datos["motivo_ruta"], datos["transcripcion"]) == \
        ("audio", "chat", "Saludo.", "hola")
    assert datos["audio_formato"] == "wav" and base64.b64decode(datos["audio_b64"])[:4] == b"RIFF"


def test_coste_sin_langfuse_es_503():
    r = TestClient(main.app).get("/multimodal/coste/x")
    assert r.status_code == 503 and "LANGFUSE" in r.json()["detail"]
