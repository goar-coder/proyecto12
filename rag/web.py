"""Búsqueda web con Tavily (fuente de respaldo del CRAG)."""

from functools import lru_cache

from config.settings import tavily_api_key

N_RESULTADOS_WEB = 3


@lru_cache(maxsize=1)
def _cliente():
    if not tavily_api_key():
        raise RuntimeError("Falta TAVILY_API_KEY en .env para la búsqueda web del CRAG.")
    from langchain_tavily import TavilySearch  # import perezoso: los tests no lo necesitan

    return TavilySearch(max_results=N_RESULTADOS_WEB, topic="general", search_depth="basic")


def buscar_en_web(consulta: str, n: int = N_RESULTADOS_WEB) -> list[dict]:
    """Devuelve [{"url", "titulo", "contenido"}] para la consulta."""
    salida = _cliente().invoke({"query": consulta})
    resultados = salida.get("results", []) if isinstance(salida, dict) else []
    return [
        {"url": r["url"], "titulo": r.get("title", ""), "contenido": r.get("content", "")}
        for r in resultados[:n]
        if r.get("url") and r.get("content")
    ]
