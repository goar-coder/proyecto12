"""Trazas y coste en Langfuse sin red: se capturan en memoria los spans que el SDK exportaría
(como en proyecto6) y se comprueba que una conversación es una sesión y que STT, TTS y las
búsquedas web llevan su coste."""

import base64
import json
import uuid
from types import SimpleNamespace

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

import observabilidad as obs
from grafos import v6_multimodal as v6
from llm import audio
from tests.falsos_v6 import Buscador, modelo, ruta, wav_silencio


def test_coste_transcripcion_por_tokens_y_por_duracion():
    uso = SimpleNamespace(type="tokens", input_tokens=1000, output_tokens=100,
                          input_token_details=SimpleNamespace(audio_tokens=1000, text_tokens=0))
    usage, coste = audio.coste_transcripcion(uso)
    assert usage == {"input_audio": 1000, "input_text": 0, "output": 100}
    assert coste["total"] == pytest.approx(1000 * 3.0 / 1e6 + 100 * 5.0 / 1e6)
    _, coste = audio.coste_transcripcion(SimpleNamespace(type="duration", seconds=30))
    assert coste["total"] == pytest.approx(0.003)
    assert audio.coste_transcripcion(None) == ({}, {})


def test_duracion_wav():
    assert audio.duracion_wav(wav_silencio(2.5)) == pytest.approx(2.5)
    assert audio.duracion_wav(b"no es un wav") == 0.0


@pytest.fixture
def spans(monkeypatch):
    from langfuse import Langfuse

    # Clave distinta por test: el SDK reutiliza el procesador de spans por clave pública.
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", f"pk-lf-test-{uuid.uuid4().hex[:8]}")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-test")
    monkeypatch.setenv("LANGFUSE_BASE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("EVENTHUB_LANGFUSE_TRACING", "1")
    exportador = InMemorySpanExporter()
    cliente = Langfuse(span_exporter=exportador, mask_otel_spans=obs._mask_otel_spans)
    monkeypatch.setattr(obs, "cliente_langfuse", lambda: cliente)
    yield exportador, cliente


def _openai_falso():
    uso = SimpleNamespace(type="tokens", input_tokens=500, output_tokens=40,
                          input_token_details=SimpleNamespace(audio_tokens=500, text_tokens=0))
    return SimpleNamespace(audio=SimpleNamespace(
        transcriptions=SimpleNamespace(create=lambda **kw: SimpleNamespace(
            text="Hazme un plan para ir al festival, mi email es ana.gomez@example.com", usage=uso)),
        speech=SimpleNamespace(create=lambda **kw: SimpleNamespace(content=wav_silencio(6.0))),
    ))


def test_turno_por_voz_con_investigacion_registra_todos_los_costes(spans, monkeypatch, datos_temporales):
    exportador, cliente = spans
    monkeypatch.setattr(audio, "_cliente", _openai_falso)
    plan = {"subpreguntas": [{"pregunta": f"p{i}", "consulta_web": f"q{i}"} for i in range(3)]}
    informe = {"titulo": "Plan", "resumen": "Resumen [F1].", "secciones": [{"titulo": "Viaje", "texto": "Tren [F1]."}],
               "fuentes_usadas": ["F1"]}
    m = modelo([], DecisionRuta=[ruta("investigar", "Varias búsquedas externas.")],
               PlanInvestigacion=[plan], InformeInvestigacion=[informe])
    grafo = v6.construir_grafo(m, buscador_web=Buscador(), transcriptor=None, sintetizador=None)

    r = v6.enviar(grafo, "sesion-voz", audio={"audio_b64": base64.b64encode(b"x").decode(), "audio_formato": "webm"})
    cliente.flush()
    assert r["ruta"] == "investigar" and r["audio_respuesta"].endswith(".wav")

    finalizados = exportador.get_finished_spans()
    por_nombre: dict[str, list] = {}
    for s in finalizados:
        por_nombre.setdefault(s.name, []).append(s)

    raiz = por_nombre[obs.NOMBRE_TRAZA][0]
    assert raiz.attributes["langfuse.observation.type"] == "agent"
    assert json.loads(raiz.attributes["langfuse.observation.input"])["audio"].startswith("webm")
    assert raiz.attributes["langfuse.observation.output"].strip('"').startswith("**Plan**")
    assert raiz.attributes["langfuse.observation.metadata.ruta"].strip('"') == "investigar"

    # Una conversación = una sesión: todas las observaciones llevan session_id = thread_id
    assert {s.attributes.get("session.id") for s in finalizados} == {"sesion-voz"}

    def coste(span):
        return json.loads(span.attributes["langfuse.observation.cost_details"])["total"]

    stt = por_nombre["transcribir-audio"][0]
    assert stt.attributes["langfuse.observation.model.name"] == "gpt-4o-mini-transcribe"
    assert coste(stt) == pytest.approx(500 * 3.0 / 1e6 + 40 * 5.0 / 1e6)
    assert "a***@example.com" in stt.attributes["langfuse.observation.output"]  # email enmascarado

    tts = por_nombre["sintetizar-voz"][0]
    assert coste(tts) == pytest.approx(6.0 / 60 * 0.015)

    web = por_nombre["busqueda-web"]
    assert len(web) == 3 and all(coste(s) == pytest.approx(0.008) for s in web)
    assert all(s.attributes["langfuse.observation.type"] == "generation" for s in web)


def test_coste_sesion_agrupa_por_turno_y_tipo(monkeypatch):
    from datetime import datetime, timedelta

    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-x")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-x")
    monkeypatch.setenv("EVENTHUB_LANGFUSE_TRACING", "1")
    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com")
    t0 = datetime(2026, 12, 8, 10, 0)

    def o(trace, nombre, tipo="GENERATION", coste=None, modelo=None, meta=None, minuto=0):
        return SimpleNamespace(trace_id=trace, name=nombre, type=tipo, total_cost=coste, model=modelo,
                               metadata=meta, start_time=t0 + timedelta(minutes=minuto), end_time=t0,
                               project_id="proy")

    datos = [
        o("t2", obs.NOMBRE_TRAZA, "AGENT", meta={"modalidad": "audio", "ruta": "investigar"}, minuto=5),
        o("t1", obs.NOMBRE_TRAZA, "AGENT", meta={"modalidad": "imagen", "ruta": "herramientas"}),
        o("t1", "ChatOpenAI", coste=0.002, modelo="gpt-4.1-mini"),
        o("t1", "agente", "CHAIN"),
        o("t2", "transcribir-audio", coste=0.0005),
        o("t2", "busqueda-web", coste=0.008, modelo="tavily-search"),
        o("t2", "busqueda-web", coste=0.008, modelo="tavily-search"),
        o("t2", "ChatOpenAI", coste=0.003, modelo="gpt-4.1-mini"),
        o("t2", "sintetizar-voz", coste=0.0015),
    ]
    paginas = [SimpleNamespace(data=datos[:4], meta=SimpleNamespace(cursor="c")),
               SimpleNamespace(data=datos[4:], meta=SimpleNamespace(cursor=None))]
    llamadas = []

    def get_many(**kw):
        llamadas.append(kw)
        return paginas[len(llamadas) - 1]

    falso = SimpleNamespace(flush=lambda: None, api=SimpleNamespace(observations=SimpleNamespace(get_many=get_many)))
    monkeypatch.setattr(obs, "cliente_langfuse", lambda: falso)

    informe = obs.coste_sesion("hilo-1", turnos_esperados=2)
    assert llamadas[0]["session_id"] == "hilo-1" and llamadas[1]["cursor"] == "c"
    assert [t["trace_id"] for t in informe["turnos"]] == ["t1", "t2"]  # en orden temporal
    t1, t2 = informe["turnos"]
    assert (t1["modalidad"], t1["ruta"], t1["llm"], t1["total"]) == ("imagen", "herramientas", 0.002, 0.002)
    assert t2["web"] == pytest.approx(0.016) and t2["stt"] == 0.0005 and t2["tts"] == 0.0015
    assert informe["total"]["total"] == pytest.approx(0.023)
    assert informe["url"] == "https://cloud.langfuse.com/project/proy/sessions/hilo-1"
    tabla = obs.tabla_coste_markdown(informe)
    assert "| 2 | audio | investigar | $0.00300 | $0.00050 | $0.00150 | $0.01600 | $0.02100 |" in tabla
    assert "**$0.02300**" in tabla


def test_coste_sesion_sin_langfuse_da_error_claro():
    with pytest.raises(RuntimeError, match="LANGFUSE_PUBLIC_KEY"):
        obs.coste_sesion("x")
