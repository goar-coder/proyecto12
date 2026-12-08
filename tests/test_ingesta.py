"""`python -m rag.ingesta --si-vacia` (servicio `ingesta` de docker compose), sin PostgreSQL."""

from rag import ingesta


def test_si_vacia_no_ingesta_si_ya_hay_fragmentos(monkeypatch, capsys):
    monkeypatch.setattr(ingesta, "hay_fragmentos", lambda: True)
    monkeypatch.setattr(ingesta, "conectar", lambda: (_ for _ in ()).throw(AssertionError("no debe conectar")))
    ingesta.main(["--si-vacia"])
    assert "no se ingesta" in capsys.readouterr().out


def test_si_vacia_ingesta_si_la_tabla_esta_vacia(monkeypatch):
    llamadas = []
    monkeypatch.setattr(ingesta, "hay_fragmentos", lambda: False)
    monkeypatch.setattr(ingesta, "conocimiento_dir", lambda: (_ for _ in ()).throw(RuntimeError("sigue")))
    try:
        ingesta.main(["--si-vacia"])
    except RuntimeError as e:
        llamadas.append(str(e))
    assert llamadas == ["sigue"]  # pasó la comprobación y fue a buscar los documentos
