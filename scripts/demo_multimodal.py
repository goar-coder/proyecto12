"""Prueba de entrega del proyecto12: agente multimodal v6 (llama a OpenAI, Tavily y pgvector).

Genera docs/entrega_multimodal.md y la carpeta entrega/proyecto12/ con:
  1. Hilo A: foto de una entrada + «¿a qué hora abren puertas?» y preguntas de seguimiento;
     en el turno 3 la imagen del turno 1 se usa solo desde la memoria multimodal.
  2. Hilo B: una nota de voz → transcripción → respuesta en texto y en audio (.wav).
  3. Hilo C: un cartel y después una petición de deep research («ese festival») con el
     informe final, sus fuentes y el número de búsquedas usadas frente al límite.
  4. En cada turno, la ruta elegida por el grafo y su justificación.
  5. El coste de cada conversación medido en Langfuse (sesión = thread_id).
  6. El diagrama del grafo con el subgrafo `investigar` visible.

Requisitos: OPENAI_API_KEY, TAVILY_API_KEY, LANGFUSE_* en .env, `docker compose up -d` y
`python -m rag.ingesta`, y las muestras (`python scripts/generar_muestras.py`).
Trabaja sobre una COPIA temporal de data/ (EVENTHUB_DATA_DIR).

Uso:  python scripts/demo_multimodal.py
"""

import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

ENTREGA = RAIZ / "entrega" / "proyecto12"
_tmp = Path(tempfile.mkdtemp(prefix="eventhub_multimodal_"))
shutil.copytree(RAIZ / "data", _tmp / "data")
os.environ["EVENTHUB_DATA_DIR"] = str(_tmp / "data")
os.environ["EVENTHUB_AUDIO_DIR"] = str(ENTREGA / "audio")

import observabilidad as obs  # noqa: E402
from config import settings  # noqa: E402
from grafos import v6_multimodal as v6  # noqa: E402
from grafos.comun import guardar_diagrama, guardar_diagrama_png  # noqa: E402

MUESTRAS = RAIZ / "muestras"
SALIDA = RAIZ / "docs" / "entrega_multimodal.md"
SELLO = datetime.now().strftime("%Y%m%d-%H%M%S")
lineas: list[str] = []


def escribir(texto: str = "") -> None:
    print(texto)
    lineas.append(texto)


def bloque(texto: str, lenguaje: str = "text") -> None:
    escribir(f"```{lenguaje}")
    escribir(texto)
    escribir("```")
    escribir()


def cita(texto: str) -> None:
    for linea in texto.splitlines() or [""]:
        escribir(f"> {linea}" if linea else ">")
    escribir()


def turno(grafo, hilo: str, texto: str = "", imagen: str | None = None, audio: str | None = None) -> dict:
    img = v6.imagen_desde_archivo(MUESTRAS / imagen) if imagen else None
    aud = v6.audio_desde_archivo(MUESTRAS / audio) if audio else None
    r = v6.enviar(grafo, hilo, texto, img, aud, tags=["demo-entrega"])

    usuario = texto
    if imagen:
        usuario = f"![{imagen}](../entrega/proyecto12/{imagen}) " + (texto or "")
    if audio:
        usuario = f"🎤 nota de voz [`{audio}`](../entrega/proyecto12/{audio})"
    escribir(f"**Usuario** (`{hilo}`): {usuario}")
    escribir()
    if r["transcripcion"]:
        escribir(f"*Transcripción (STT, `{settings.modelo_stt()}`):* «{r['transcripcion']}»")
        escribir()
    if r["datos_imagen"]:
        escribir(f"*Datos extraídos de la imagen ({r['datos_imagen']['id']}, estructura `DatosImagen` validada):*")
        bloque(json.dumps(r["datos_imagen"], ensure_ascii=False, indent=2), "json")
    escribir(f"*Ruta:* **{r['ruta']}** — {r['motivo_ruta']}")
    escribir()
    if r["herramientas"]:
        escribir("*Herramientas:* " + ", ".join(
            f"`{h['nombre']}({json.dumps(h['argumentos'], ensure_ascii=False)})`" for h in r["herramientas"]))
        escribir()
    if r["investigacion"]:
        inv = r["investigacion"]
        escribir(f"*Investigación:* {len(inv['subpreguntas'])} subpreguntas, **{inv['busquedas']} búsquedas** "
                 f"(límite {inv['limite_busquedas']}, tiempo máximo {settings.tiempo_max_investigacion():g} s), "
                 f"{inv['segundos']} s.")
        escribir()
        bloque("\n".join([*(f"{i}. {s}" for i, s in enumerate(inv["subpreguntas"], 1)), "", *inv["traza"]]))
    escribir("**Asistente:**")
    escribir()
    cita(r["respuesta"])
    if r["audio_respuesta"]:
        nombre = Path(r["audio_respuesta"]).name
        escribir(f"*Respuesta en audio (TTS, `{settings.modelo_tts()}`, voz `{settings.voz_tts()}`):* "
                 f"[`audio/{nombre}`](../entrega/proyecto12/audio/{nombre})")
        escribir()
    return r


def coste(hilo: str, turnos: int) -> None:
    escribir(f"**Coste de la conversación `{hilo}` (Langfuse):**")
    escribir()
    try:
        escribir(obs.tabla_coste_markdown(obs.coste_sesion(hilo, turnos_esperados=turnos, espera_max=120)))
    except Exception as e:  # sin claves, Langfuse caído...
        escribir(f"_No se pudo leer el coste en Langfuse: {type(e).__name__}: {e}_")
    escribir()


def comprobar_requisitos() -> None:
    faltan = [n for n, ok in [
        ("OPENAI_API_KEY", settings.openai_api_key()), ("TAVILY_API_KEY", settings.tavily_api_key()),
        ("LANGFUSE_PUBLIC_KEY/LANGFUSE_SECRET_KEY", settings.langfuse_tracing()),
        ("muestras/ (python scripts/generar_muestras.py)", (MUESTRAS / "nota_voz.wav").exists()),
    ] if not ok]
    if faltan:
        sys.exit("Faltan requisitos para la demo: " + ", ".join(faltan))


def main() -> None:
    comprobar_requisitos()
    ENTREGA.mkdir(parents=True, exist_ok=True)
    for nombre in ("entrada_EH-1003.jpg", "cartel_brisa_del_sur.png", "nota_voz.wav"):
        shutil.copy(MUESTRAS / nombre, ENTREGA / nombre)

    grafo = v6.construir_grafo()
    hilos = {"A": f"demo-entrada-{SELLO}", "B": f"demo-voz-{SELLO}", "C": f"demo-investigar-{SELLO}"}

    escribir("# Entrega proyecto12: agente multimodal con investigación autónoma (grafo v6)")
    escribir()
    escribir(f"Generado con `python scripts/demo_multimodal.py` el {datetime.now():%d/%m/%Y %H:%M}. "
             f"Modelo de chat y visión `{settings.openai_model()}`, STT `{settings.modelo_stt()}`, "
             f"TTS `{settings.modelo_tts()}`, búsqueda web Tavily. Cada conversación es una sesión de "
             "Langfuse (`session_id` = `thread_id`).")
    escribir()
    escribir("Diseño y justificación: [multimodal.md](multimodal.md).")
    escribir()

    escribir("## 1. Diagrama del grafo (con el subgrafo `investigar` visible)")
    escribir()
    mmd = guardar_diagrama(grafo, "v6", xray=True)
    shutil.copy(mmd, ENTREGA / "diagrama_v6.mmd")
    try:
        shutil.copy(guardar_diagrama_png(grafo, "v6", xray=True), ENTREGA / "diagrama_v6.png")
        escribir("![Diagrama v6](../entrega/proyecto12/diagrama_v6.png)")
        escribir()
    except Exception as e:  # mermaid.ink sin conexión
        escribir(f"_(No se pudo generar el PNG: {type(e).__name__}; se incluye el Mermaid.)_")
        escribir()
    bloque(mmd.read_text(encoding="utf-8"), "mermaid")

    escribir("## 2. Foto de una entrada y preguntas de seguimiento (memoria multimodal)")
    escribir()
    a = hilos["A"]
    turno(grafo, a, "¿A qué hora abren puertas?", imagen="entrada_EH-1003.jpg")
    turno(grafo, a, "¿Qué otros conciertos hay en Madrid ese mes?")
    turno(grafo, a, "¿En qué sector era mi entrada y cuál es su número de pedido?")
    turno(grafo, a, "¿Ese pedido está pagado? Mi email es ana.gomez@example.com")
    escribir("Estado guardado del hilo (la imagen se conserva como datos validados, no en bruto):")
    escribir()
    bloque(v6.formatear_estado(grafo, a))

    escribir("## 3. Nota de voz con respuesta en audio")
    escribir()
    turno(grafo, hilos["B"], audio="nota_voz.wav")

    escribir("## 4. Deep research: plan para ir al festival del cartel")
    escribir()
    c = hilos["C"]
    turno(grafo, c, "Mira este cartel", imagen="cartel_brisa_del_sur.png")
    turno(grafo, c, "¿Qué incluye el abono y se puede acampar?")
    turno(grafo, c, "Quiero ir a ese festival. Hazme un plan con cómo llegar desde Valencia, "
                    "dónde dormir cerca y qué llevar según el tiempo previsto.")

    escribir("## 5. Coste por conversación (Langfuse)")
    escribir()
    escribir("LLM incluye el chat, el enrutador, la visión y el planificador/redactor de la investigación "
             "(Langfuse calcula su coste por tokens). STT, TTS y Web se registran a mano con `cost_details` "
             "(precios en `config/settings.py`).")
    escribir()
    obs.flush()
    coste(a, 4)
    coste(hilos["B"], 1)
    coste(c, 3)

    SALIDA.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    (ENTREGA / "README.md").write_text(
        "# Entrega proyecto12\n\nInforme completo: [docs/entrega_multimodal.md](../../docs/entrega_multimodal.md)\n\n"
        "- `diagrama_v6.png` / `.mmd`: grafo con el subgrafo `investigar`.\n"
        "- `entrada_EH-1003.jpg`, `cartel_brisa_del_sur.png`, `nota_voz.wav`: entradas de la demo.\n"
        "- `audio/`: respuestas por voz generadas.\n", encoding="utf-8")
    print(f"\nInforme: {SALIDA.relative_to(RAIZ)}  ·  Archivos: {ENTREGA.relative_to(RAIZ)}/")


if __name__ == "__main__":
    main()
