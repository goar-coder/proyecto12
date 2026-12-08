"""Subgrafo `investigar` (deep research) sin OpenAI ni Tavily."""

import time

import pytest
from langchain_core.messages import HumanMessage
from pydantic import ValidationError

from grafos.investigar import RESPUESTA_SIN_RESULTADOS, PlanInvestigacion, construir_subgrafo
from tests.falsos_v6 import Buscador, modelo

PETICION = ("Quiero ir al festival Brisa del Sur. Hazme un plan con cómo llegar desde Valencia, "
            "dónde dormir cerca y qué llevar según el tiempo previsto")


def _plan(n):
    return {"subpreguntas": [{"pregunta": f"Subpregunta {i}", "consulta_web": f"consulta {i}"}
                             for i in range(1, n + 1)]}


def _informe(texto="Tren de Valencia a Málaga [F1]. Hoteles [F2].", fuentes=("F1", "F2")):
    return {"titulo": "Plan Brisa del Sur", "resumen": "Resumen del plan [F1].",
            "secciones": [{"titulo": "Cómo llegar", "texto": texto}], "fuentes_usadas": list(fuentes)}


def _investigar(m, buscador, contexto=None, **limites):
    sub = construir_subgrafo(m, buscador, **limites)
    return sub.invoke({"messages": [HumanMessage(PETICION)], "contexto_multimodal": contexto or []})


def test_plan_valida_entre_3_y_5_subpreguntas():
    assert len(PlanInvestigacion.model_validate(_plan(6)).subpreguntas) == 5  # se recorta
    assert len(PlanInvestigacion.model_validate(_plan(3)).subpreguntas) == 3
    with pytest.raises(ValidationError):
        PlanInvestigacion.model_validate(_plan(2))


def test_informe_con_fuentes_reales_y_traza():
    m = modelo(PlanInvestigacion=[_plan(3)], InformeInvestigacion=[_informe()])
    buscador = Buscador()
    salida = _investigar(m, buscador)
    assert sorted(buscador.consultas) == ["consulta 1", "consulta 2", "consulta 3"]
    informe = salida["messages"][-1].text
    assert "**Plan Brisa del Sur**" in informe and "**Fuentes**" in informe
    assert "[F1] Página consulta 1 — https://ejemplo.org/" in informe
    assert [f["id"] for f in salida["fuentes"]] == ["F1", "F2"]
    assert all(f["url"].startswith("https://ejemplo.org/") for f in salida["fuentes"])
    inv = salida["investigacion"]
    assert inv["busquedas"] == 3 and inv["limite_busquedas"] == 5 and inv["omitidas"] == []
    assert "3 búsquedas web (límite 5)" in informe
    # La salida al grafo padre no incluye las claves internas del subgrafo
    assert "resultados" not in salida and "contexto_multimodal" not in salida


def test_respeta_el_limite_de_busquedas():
    m = modelo(PlanInvestigacion=[_plan(5)], InformeInvestigacion=[_informe()])
    buscador = Buscador()
    salida = _investigar(m, buscador, max_busquedas=3)
    assert len(buscador.consultas) == 3
    inv = salida["investigacion"]
    assert inv["busquedas"] == 3 and inv["omitidas"] == ["consulta 4", "consulta 5"]
    assert "Sin buscar por los límites: consulta 4, consulta 5" in salida["messages"][-1].text


def test_busquedas_en_paralelo():
    m = modelo(PlanInvestigacion=[_plan(4)], InformeInvestigacion=[_informe()])
    inicio = time.perf_counter()
    _investigar(m, Buscador(espera=0.4))
    assert time.perf_counter() - inicio < 1.2  # en serie serían 1,6 s


def test_limite_de_tiempo_abandona_busquedas_lentas():
    m = modelo(PlanInvestigacion=[_plan(3)])  # no hay informe: no debe llamarse al redactor
    salida = _investigar(m, Buscador(espera=1.0), tiempo_max_s=0.2)
    assert salida["messages"][-1].text == RESPUESTA_SIN_RESULTADOS
    assert len(salida["investigacion"]["omitidas"]) == 3
    assert not any(n == "InformeInvestigacion" for n, _ in m.recibido_estructurado)


def test_fuentes_inventadas_se_descartan():
    m = modelo(PlanInvestigacion=[_plan(3)],
               InformeInvestigacion=[_informe("Dato real [F1]. Dato inventado [F9].", ("F1", "F9"))])
    salida = _investigar(m, Buscador())
    informe = salida["messages"][-1].text
    assert "[F9]" not in informe and "Dato inventado." in informe
    assert [f["id"] for f in salida["fuentes"]] == ["F1"]
    assert "ids inventados descartados: ['F9']" in salida["investigacion"]["traza"][-1]


def test_urls_repetidas_se_cuentan_una_vez():
    m = modelo(PlanInvestigacion=[_plan(3)], InformeInvestigacion=[_informe("A [F1].", ("F1",))])
    misma = [{"url": "https://misma.org", "titulo": "Misma", "contenido": "x"}]
    salida = _investigar(m, Buscador(misma))
    assert [f["url"] for f in salida["fuentes"]] == ["https://misma.org"]


def test_errores_del_buscador_no_rompen_la_investigacion():
    def resultados(consulta):
        if consulta == "consulta 2":
            raise RuntimeError("cuota agotada")
        return [{"url": f"https://ok.org/{consulta[-1]}", "titulo": "ok", "contenido": "ok"}]
    m = modelo(PlanInvestigacion=[_plan(3)], InformeInvestigacion=[_informe("ok [F1] [F2].")])
    salida = _investigar(m, Buscador(resultados))
    assert len(salida["fuentes"]) == 2
    assert any("error (RuntimeError: cuota agotada)" in t for t in salida["investigacion"]["traza"])


def test_plan_no_valido_busca_la_pregunta_tal_cual():
    m = modelo(PlanInvestigacion=[ValueError("plan roto")], InformeInvestigacion=[_informe("x [F1].", ("F1",))])
    buscador = Buscador()
    _investigar(m, buscador)
    assert buscador.consultas == [PETICION]


def test_planificador_recibe_el_contexto_multimodal():
    m = modelo(PlanInvestigacion=[_plan(3)], InformeInvestigacion=[_informe()])
    contexto = [{"id": "IMG1", "turno": 1, "descripcion": "cartel · Brisa del Sur · Málaga"}]
    _investigar(m, Buscador(), contexto=contexto)
    nombre, mensajes = m.recibido_estructurado[0]
    assert nombre == "PlanInvestigacion"
    assert "IMG1: cartel · Brisa del Sur · Málaga" in mensajes[-1].content
