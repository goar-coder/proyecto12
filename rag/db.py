"""Conexión a PostgreSQL + pgvector."""

import psycopg
from pgvector.psycopg import register_vector

from config.settings import database_url


def conectar() -> psycopg.Connection:
    """Conexión en autocommit; cada escritura agrupada va en `conn.transaction()`."""
    conn = psycopg.connect(database_url(), autocommit=True)
    register_vector(conn)
    return conn
