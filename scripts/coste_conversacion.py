"""Coste de una conversación del agente v6 medido con Langfuse.

Una conversación es una sesión de Langfuse (session_id = thread_id). El script lee sus
observaciones y muestra el coste por turno y por tipo: LLM (chat, enrutador, visión e
investigación), STT, TTS y búsquedas web.

Uso:  python scripts/coste_conversacion.py <thread_id> [--turnos N] [--json]
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from observabilidad import coste_sesion, tabla_coste_markdown  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("thread_id")
    parser.add_argument("--turnos", type=int, default=None, help="turnos que se esperan (espera a que se ingieran)")
    parser.add_argument("--json", action="store_true", help="salida en JSON")
    args = parser.parse_args()
    informe = coste_sesion(args.thread_id, turnos_esperados=args.turnos)
    print(json.dumps(informe, ensure_ascii=False, indent=2) if args.json else tabla_coste_markdown(informe))


if __name__ == "__main__":
    main()
