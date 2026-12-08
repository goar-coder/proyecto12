import shutil
from pathlib import Path

import pytest

DATA_ORIGINAL = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture
def datos_temporales(tmp_path, monkeypatch):
    """Copia data/ a una carpeta temporal y apunta EVENTHUB_DATA_DIR a ella,
    para que los tests puedan escribir sin tocar los datos reales."""
    destino = tmp_path / "data"
    shutil.copytree(DATA_ORIGINAL, destino)
    monkeypatch.setenv("EVENTHUB_DATA_DIR", str(destino))
    return destino


@pytest.fixture(autouse=True)
def sin_langfuse_ni_audio_real(tmp_path, monkeypatch):
    """Los tests nunca envían trazas a Langfuse (aunque .env tenga claves) y los audios
    de las respuestas por voz se guardan en una carpeta temporal."""
    for clave in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
        monkeypatch.delenv(clave, raising=False)
    monkeypatch.setenv("EVENTHUB_LANGFUSE_TRACING", "0")
    monkeypatch.setenv("EVENTHUB_AUDIO_DIR", str(tmp_path / "audio"))
