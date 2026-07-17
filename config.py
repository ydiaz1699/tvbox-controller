"""
config.py - Configuración centralizada del tvbox-controller.

Carga configuración desde variables de entorno o valores por defecto.
"""

import os
from pathlib import Path

# ─── Directorio base ──────────────────────────────────────────
BASE_DIR = Path(__file__).parent

# ─── Dispositivo ──────────────────────────────────────────────
DEVICE_IP = os.getenv("TVBOX_IP", "192.168.1.50")
DEVICE_PORT = int(os.getenv("TVBOX_ADB_PORT", "5555"))
DEVICE_SERIAL = os.getenv("TVBOX_SERIAL", f"{DEVICE_IP}:{DEVICE_PORT}")

# ─── App ──────────────────────────────────────────────────────
PACKAGE = "com.android.mgandroid"
IDS_FILE = os.getenv("IDS_FILE", str(BASE_DIR / "ids.yaml"))

# ─── FastAPI ──────────────────────────────────────────────────
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8550"))

# ─── Timeouts ─────────────────────────────────────────────────
DEFAULT_WAIT = float(os.getenv("DEFAULT_WAIT", "2.0"))
CLICK_WAIT = float(os.getenv("CLICK_WAIT", "1.5"))
LOAD_TIMEOUT = float(os.getenv("LOAD_TIMEOUT", "15.0"))

# ─── Motor de Decisión ────────────────────────────────────────
# Niveles habilitados (1-5)
ENGINE_LEVELS = [int(x) for x in os.getenv("ENGINE_LEVELS", "1,2,3").split(",")]

# OCR
OCR_LANG = os.getenv("OCR_LANG", "es")
OCR_ENABLED = os.getenv("OCR_ENABLED", "true").lower() == "true"

# LLM Vision (nivel 5)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai")  # openai | anthropic
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
LLM_ENABLED = os.getenv("LLM_ENABLED", "false").lower() == "true"

# ─── Paths ────────────────────────────────────────────────────
SCREENSHOTS_DIR = BASE_DIR / "screenshots"
DUMPS_DIR = BASE_DIR / "dumps"
LOGS_DIR = BASE_DIR / "logs"

# Crear directorios
for d in [SCREENSHOTS_DIR, DUMPS_DIR, LOGS_DIR]:
    d.mkdir(exist_ok=True)

# ─── Logging ──────────────────────────────────────────────────
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
