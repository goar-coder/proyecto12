"""Ingesta de la base de conocimiento: documentos → fragmentos → embeddings → pgvector.

Cada documento .md de data/conocimiento/ empieza con una cabecera:

    ---
    tipo: recinto            (politica | faq | recinto | festival)
    titulo: Guía del recinto WiZink Center (Madrid)
    ---

El texto se trocea por secciones (`## ...`), para que cada fragmento trate un solo
tema y la cita pueda ser por sección. Las secciones largas se dividen por palabras con
solapamiento (misma fórmula que `trocear` del proyecto9). Cada fragmento empieza con
"<título> — <sección>" para que el embedding sepa de qué recinto o festival habla.

Uso:  python -m rag.ingesta            (todos los documentos; idempotente)
      python -m rag.ingesta doc.md ...
      python -m rag.ingesta --si-vacia  (solo si la tabla está vacía: arranque con docker compose)
"""

import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from psycopg.types.json import Jsonb

from config.settings import conocimiento_dir
from llm.embeddings import generar_embeddings
from rag.db import conectar

TIPOS_VALIDOS = {"politica", "faq", "recinto", "festival"}
TAM_CHUNK = 150
MAX_CHUNK = 200
SOLAPAMIENTO = 30


@dataclass
class Seccion:
    titulo: str
    texto: str


def leer_documento(ruta: Path) -> tuple[dict, str]:
    """Separa la cabecera (tipo, titulo) del cuerpo del documento."""
    texto = ruta.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", texto, re.DOTALL)
    if not m:
        raise ValueError(f"{ruta.name}: falta la cabecera --- tipo/titulo ---")
    cabecera = dict(
        linea.split(":", 1) for linea in m.group(1).splitlines() if ":" in linea
    )
    cabecera = {k.strip(): v.strip() for k, v in cabecera.items()}
    if cabecera.get("tipo") not in TIPOS_VALIDOS:
        raise ValueError(f"{ruta.name}: tipo {cabecera.get('tipo')!r} no válido ({sorted(TIPOS_VALIDOS)})")
    cabecera.setdefault("titulo", ruta.stem)
    return cabecera, texto[m.end():]


def dividir_secciones(cuerpo: str) -> list[Seccion]:
    """Divide por encabezados `## `. El texto previo al primero es la sección "Presentación"."""
    secciones: list[Seccion] = []
    actual, lineas = "Presentación", []
    for linea in cuerpo.splitlines():
        if linea.startswith("# "):  # título del documento: ya está en la cabecera
            continue
        if linea.startswith("## "):
            if " ".join(lineas).strip():
                secciones.append(Seccion(actual, "\n".join(lineas).strip()))
            actual, lineas = linea[3:].strip(), []
        else:
            lineas.append(linea)
    if " ".join(lineas).strip():
        secciones.append(Seccion(actual, "\n".join(lineas).strip()))
    return secciones


def trocear(texto: str, tam: int = TAM_CHUNK, maximo: int = MAX_CHUNK, solapamiento: int = SOLAPAMIENTO) -> list[str]:
    """Trocea por palabras en fragmentos equilibrados con `solapamiento` palabras comunes."""
    palabras = texto.split()
    n_palabras = len(palabras)
    if n_palabras == 0:
        return []
    if n_palabras <= maximo:
        return [" ".join(palabras)]
    n = math.ceil((n_palabras - solapamiento) / (tam - solapamiento))
    paso = math.ceil((n_palabras - solapamiento) / n)
    return [
        " ".join(palabras[i * paso: min(i * paso + paso + solapamiento, n_palabras)])
        for i in range(n)
    ]


def fragmentar_documento(ruta: Path) -> list[tuple[str, dict]]:
    """Devuelve [(contenido, metadata)] de un documento, sin llamar a OpenAI."""
    cabecera, cuerpo = leer_documento(ruta)
    piezas = []
    for seccion in dividir_secciones(cuerpo):
        for trozo in trocear(seccion.texto):
            piezas.append((f"{cabecera['titulo']} — {seccion.titulo}\n{trozo}", seccion.titulo))
    return [
        (contenido, {
            "documento": ruta.stem,
            "archivo": ruta.name,
            "tipo": cabecera["tipo"],
            "titulo": cabecera["titulo"],
            "seccion": seccion,
            "chunk": i,
            "total_chunks": len(piezas),
        })
        for i, (contenido, seccion) in enumerate(piezas)
    ]


def ingestar_documento(conn, ruta: Path) -> int:
    """Sustituye los fragmentos del documento (DELETE + INSERT en una transacción).

    Los embeddings se piden antes de abrir la transacción (es una llamada de red)."""
    fragmentos = fragmentar_documento(ruta)
    vectores = generar_embeddings([c for c, _ in fragmentos])
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM fragmentos WHERE metadata->>'documento' = %s", (ruta.stem,))
        cur.executemany(
            "INSERT INTO fragmentos (contenido, embedding, metadata) VALUES (%s, %s, %s)",
            [(c, v, Jsonb(m)) for (c, m), v in zip(fragmentos, vectores)],
        )
    return len(fragmentos)


def hay_fragmentos() -> bool:
    with conectar() as conn, conn.cursor() as cur:
        cur.execute("SELECT EXISTS (SELECT 1 FROM fragmentos)")
        return cur.fetchone()[0]


def main(argv: list[str]) -> None:
    # --si-vacia: solo ingesta si la tabla está vacía (lo usa docker compose en cada arranque
    # para no volver a pagar los embeddings si la base de conocimiento ya está cargada).
    si_vacia = "--si-vacia" in argv
    argv = [a for a in argv if a != "--si-vacia"]
    if si_vacia and hay_fragmentos():
        print("La base de conocimiento ya tiene fragmentos: no se ingesta (--si-vacia).")
        return
    rutas = [Path(a) for a in argv] or sorted(conocimiento_dir().glob("*.md"))
    if not rutas:
        raise SystemExit(f"No hay documentos en {conocimiento_dir()}")
    total = 0
    with conectar() as conn:
        for ruta in rutas:
            cabecera, _ = leer_documento(ruta)
            n = ingestar_documento(conn, ruta)
            total += n
            print(f"{ruta.name:38} tipo={cabecera['tipo']:9} fragmentos={n}")
        with conn.cursor() as cur:
            cur.execute("SELECT metadata->>'tipo', count(*) FROM fragmentos GROUP BY 1 ORDER BY 1")
            por_tipo = ", ".join(f"{t}={n}" for t, n in cur.fetchall())
    print(f"Ingestados {total} fragmentos de {len(rutas)} documentos. En la BD por tipo: {por_tipo}")


if __name__ == "__main__":
    main(sys.argv[1:])
