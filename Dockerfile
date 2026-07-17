FROM python:3.11-slim

WORKDIR /app

# Dependencias del sistema para OpenCV y OCR
RUN apt-get update && apt-get install -y --no-install-recommends \
    adb \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

# Instalar dependencias Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código
COPY . .

# Crear directorios
RUN mkdir -p screenshots dumps logs

# Puerto
EXPOSE 8550

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:8550/health || exit 1

# Ejecutar
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8550"]
