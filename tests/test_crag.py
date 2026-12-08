"""Grafo CRAG (v5) sin OpenAI, PostgreSQL ni Tavily: modelo, recuperador y buscador falsos."""

from langchain_core.runnables import RunnableLambda

from grafos import v5_crag
from grafos.v5_crag import (
    MAX_INTENTOS,
    RESPUESTA_SIN_INFO_CRAG,
    ConsultaReescrita,
    EvaluacionDocumento,
    PuntuacionDocumento,
    RespuestaCitada,
)
from rag.recuperador import Fragmento


class ModeloFalso:
    """Imita `with_structured_output`: cada esquema responde con una función de los mensajes."""

    def __init__(self, relevante=lambda texto: "no", buscable=True, fuentes=("I1",), puntuacion=lambda t: 5):
        self.relevante, self.buscable, self.fuentes, self.puntuacion = relevante, buscable, list(fuentes), puntuacion
        self.llamadas: dict[str, int] = {}

    def with_structured_output(self, esquema):
        def responder(mensajes):
            self.llamadas[esquema.__name__] = self.llamadas.get(esquema.__name__, 0) + 1
            texto = mensajes[-1][1]
            if esquema is EvaluacionDocumento:
                return EvaluacionDocumento(relevante=self.relevante(texto), motivo="prueba")
            if esquema is ConsultaReescrita:
                return ConsultaReescrita(buscable=self.buscable, consulta="consulta reescrita" if self.buscable else "",
                                         motivo="prueba")
            if esquema is PuntuacionDocumento:
                return PuntuacionDocumento(puntuacion=self.puntuacion(texto))
            if esquema is RespuestaCitada:
                return RespuestaCitada(respuesta="Respuesta [I1]", fuentes=self.fuentes)
            raise AssertionError(esquema)
        return RunnableLambda(responder)


def _recuperador(*contenidos):
    def recuperar(pregunta, k):
        return [Fragmento(i, c, {"archivo": f"doc{i}.md", "seccion": "S", "tipo": "recinto"}, 0.5)
                for i, c in enumerate(contenidos[:k], 1)]
    return recuperar


class BuscadorFalso:
    def __init__(self, resultados):
        self.resultados, self.consultas = resultados, []

    def __call__(self, consulta, n=3):
        self.consultas.append(consulta)
        return self.resultados


def _nodos(estado):
    return [linea.split(" ")[0].split(":")[0] for linea in estado["traza"]]


def test_todos_relevantes_va_directo_a_generar():
    modelo = ModeloFalso(relevante=lambda t: "si")
    buscador = BuscadorFalso([])
    g = v5_crag.construir_grafo(modelo, _recuperador("a", "b", "c", "d"), buscador)
    estado = v5_crag.preguntar(g, "pregunta")
    assert _nodos(estado) == ["recuperar", "evaluar_documentos", "generar"]
    assert buscador.consultas == []
    assert estado["fuentes"] == [{"id": "I1", "origen": "interno", "fuente": "doc1.md › S"}]


def test_alguno_irrelevante_reescribe_y_busca_en_web():
    # Solo el fragmento "util" es relevante; el resultado web también.
    modelo = ModeloFalso(relevante=lambda t: "si" if "util" in t else "no", fuentes=["I1", "W1"])
    buscador = BuscadorFalso([{"url": "https://ejemplo.org/metro", "titulo": "Metro", "contenido": "info util web"}])
    g = v5_crag.construir_grafo(modelo, _recuperador("util", "otro", "otro", "otro"), buscador)
    estado = v5_crag.preguntar(g, "pregunta")
    assert _nodos(estado) == ["recuperar", "evaluar_documentos", "reescribir_consulta", "buscar_web",
                              "evaluar_documentos", "generar"]
    assert buscador.consultas == ["consulta reescrita"]
    assert [d["id"] for d in estado["relevantes"]] == ["I1", "W1"]
    origenes = {f["id"]: f["origen"] for f in estado["fuentes"]}
    assert origenes == {"I1": "interno", "W1": "web"}
    assert "web: https://ejemplo.org/metro" in v5_crag.texto_con_fuentes(estado)


def test_limite_de_reintentos_evita_el_bucle():
    modelo = ModeloFalso(relevante=lambda t: "no")
    buscador = BuscadorFalso([{"url": "https://x.org", "titulo": "x", "contenido": "nada"}])
    g = v5_crag.construir_grafo(modelo, _recuperador("a", "b"), buscador)
    estado = v5_crag.preguntar(g, "pregunta")
    assert estado["intentos"] == MAX_INTENTOS
    assert len(buscador.consultas) == MAX_INTENTOS
    assert _nodos(estado)[-1] == "generar"
    assert estado["respuesta"] == RESPUESTA_SIN_INFO_CRAG and estado["fuentes"] == []
    assert "RespuestaCitada" not in modelo.llamadas  # sin contexto no se llama al LLM


def test_pregunta_no_buscable_no_va_a_la_web():
    modelo = ModeloFalso(relevante=lambda t: "no", buscable=False)
    buscador = BuscadorFalso([])
    g = v5_crag.construir_grafo(modelo, _recuperador("a"), buscador)
    estado = v5_crag.preguntar(g, "¿cuánto cuesta?")
    assert _nodos(estado) == ["recuperar", "evaluar_documentos", "reescribir_consulta", "generar"]
    assert buscador.consultas == []
    assert estado["respuesta"] == RESPUESTA_SIN_INFO_CRAG


def test_fuentes_inventadas_se_descartan():
    modelo = ModeloFalso(relevante=lambda t: "si", fuentes=["I1", "I9", "https://inventada.org"])
    g = v5_crag.construir_grafo(modelo, _recuperador("a"), BuscadorFalso([]))
    estado = v5_crag.preguntar(g, "pregunta")
    assert [f["id"] for f in estado["fuentes"]] == ["I1"]


def test_reranking_reordena_y_deja_k():
    modelo = ModeloFalso(relevante=lambda t: "si", puntuacion=lambda t: 9 if "mejor" in t else 1)
    contenidos = [f"c{i}" for i in range(7)] + ["mejor"]
    g = v5_crag.construir_grafo(modelo, _recuperador(*contenidos), BuscadorFalso([]), reranking=True)
    estado = v5_crag.preguntar(g, "pregunta")
    assert _nodos(estado)[:3] == ["recuperar", "reordenar", "evaluar_documentos"]
    assert len(estado["relevantes"]) == v5_crag.K_RECUPERAR
    assert estado["relevantes"][0]["contenido"] == "mejor" and estado["relevantes"][0]["id"] == "I1"


def test_diagrama_tiene_los_nodos(tmp_path, monkeypatch):
    monkeypatch.setattr("grafos.comun.CARPETA_DIAGRAMAS", tmp_path)
    from grafos.comun import guardar_diagrama
    g = v5_crag.construir_grafo(ModeloFalso(), _recuperador("a"), BuscadorFalso([]))
    texto = guardar_diagrama(g, "v5_crag").read_text(encoding="utf-8")
    for nodo in ["recuperar", "evaluar_documentos", "reescribir_consulta", "buscar_web", "generar"]:
        assert nodo in texto


def test_troceado_por_secciones_con_metadatos(tmp_path):
    from rag.ingesta import fragmentar_documento
    doc = tmp_path / "recinto_x.md"
    doc.write_text("---\ntipo: recinto\ntitulo: Recinto X\n---\n# Recinto X\nIntro.\n\n## Accesos\nPuerta A.\n\n"
                   "## Horarios\n" + "palabra " * 450, encoding="utf-8")
    fragmentos = fragmentar_documento(doc)
    assert [m["seccion"] for _, m in fragmentos][:2] == ["Presentación", "Accesos"]
    assert len(fragmentos) > 3  # la sección larga se divide
    assert all(m["tipo"] == "recinto" and m["documento"] == "recinto_x" for _, m in fragmentos)
    assert fragmentos[1][0].startswith("Recinto X — Accesos")
