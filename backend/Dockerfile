# API VetConnect Maule (VET-19). Construir desde la raíz: docker compose build api
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=America/Santiago

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN useradd --create-home vetconnect && chown -R vetconnect /app
USER vetconnect

EXPOSE 8000
# Un solo proceso: la bandeja de notificaciones y los recordatorios viven en memoria.
# Render/Railway entregan el puerto en $PORT; localmente se usa 8000.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
