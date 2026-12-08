# Imagen de la aplicación EventHub (FastAPI + agentes LangChain/LangGraph).
# La usan los servicios `app` (API en el puerto 9000) e `ingesta` de docker-compose.yml.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencias primero: esta capa se reutiliza mientras no cambie requirements.txt.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Usuario sin privilegios; salidas/ (audios de respuesta) y data/ (reservas) deben ser escribibles.
RUN useradd --create-home --uid 1000 eventhub \
    && mkdir -p /app/salidas/audio \
    && chown -R eventhub:eventhub /app/salidas /app/data
USER eventhub

EXPOSE 9000
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9000/health', timeout=4)"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "9000"]
