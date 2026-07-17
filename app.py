"""
app.py - FastAPI REST API para controlar el TV Box.

Endpoints accesibles desde Home Assistant, n8n, o cualquier
cliente HTTP en la red local.

Uso:
    uvicorn app:app --host 0.0.0.0 --port 8550

Endpoints principales:
    POST /live          → Ir a TV en vivo
    POST /series        → Ir a Series
    POST /movies        → Ir a Películas
    POST /channel       → Sintonizar canal
    POST /search        → Buscar canal
    GET  /status        → Estado actual
    GET  /channels      → Lista de canales
    POST /key           → Enviar keycode
    POST /screenshot    → Captura de pantalla
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from contextlib import asynccontextmanager
from loguru import logger

from actions import TVActions
from engine import DecisionEngine
import config


# ─── Modelos Pydantic ─────────────────────────────────────────

class ChannelRequest(BaseModel):
    name: str

class SearchRequest(BaseModel):
    query: str

class KeyRequest(BaseModel):
    keycode: int

class GoalRequest(BaseModel):
    """Para el motor de decisión (Nivel C)."""
    goal: str
    verify: bool = True


# ─── Lifespan (conexión al iniciar) ──────────────────────────

tv: Optional[TVActions] = None
engine: Optional[DecisionEngine] = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Conecta al dispositivo al iniciar el servidor."""
    global tv, engine
    logger.info("Iniciando tvbox-controller...")
    try:
        tv = TVActions()
        tv.connect()
        engine = DecisionEngine(tv.mg)
        logger.info("Listo. Dispositivo conectado.")
    except Exception as e:
        logger.error(f"Error inicial: {e}")
        logger.warning("Servidor iniciado sin conexión.")
        tv = TVActions()
        engine = DecisionEngine(tv.mg)
    yield
    logger.info("Apagando tvbox-controller...")


# ─── App FastAPI ──────────────────────────────────────────────

app = FastAPI(
    title="TVBox Controller",
    description="API REST para controlar Android TV Box con MGAndroid",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS (para panel web)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Health / Status ──────────────────────────────────────────

@app.get("/")
async def root():
    return {"service": "tvbox-controller", "version": "1.0.0"}

@app.get("/health")
async def health():
    connected = tv.mg.device.is_connected if tv else False
    return {"status": "ok" if connected else "disconnected"}

@app.get("/status")
async def status():
    """Estado completo del TV Box y la app."""
    try:
        return tv.status()
    except Exception as e:
        raise HTTPException(500, str(e))

@app.post("/connect")
async def connect():
    """Reconectar al dispositivo."""
    try:
        return tv.connect()
    except Exception as e:
        raise HTTPException(500, str(e))


# ─── Navegación ──────────────────────────────────────────────

@app.post("/live")
async def live():
    """Ir a TV en vivo."""
    return tv.live()

@app.post("/series")
async def series():
    """Ir a Series."""
    return tv.series()

@app.post("/movies")
async def movies():
    """Ir a Películas."""
    return tv.movies()

@app.post("/anime")
async def anime():
    """Ir a Anime."""
    return tv.anime()

@app.post("/special")
async def special():
    """Ir a Especial."""
    return tv.special()

@app.post("/home")
async def home():
    """Volver al home."""
    return tv.home()

@app.post("/back")
async def back():
    """Presionar back."""
    return tv.back()

@app.post("/settings")
async def settings():
    """Abrir ajustes."""
    return tv.settings()

@app.post("/history")
async def history():
    """Abrir historial."""
    return tv.history()

@app.post("/favorites")
async def favorites():
    """Abrir favoritos."""
    return tv.favorites()


# ─── Canales ─────────────────────────────────────────────────

@app.post("/channel")
async def channel(req: ChannelRequest):
    """Sintonizar un canal por nombre."""
    return tv.channel(req.name)

@app.post("/channel/up")
async def channel_up():
    """Canal siguiente."""
    return tv.channel_up()

@app.post("/channel/down")
async def channel_down():
    """Canal anterior."""
    return tv.channel_down()

@app.get("/channels")
async def channels(category: str = Query("Lista")):
    """Lista canales visibles de una categoría."""
    return tv.channel_list(category)

@app.post("/search")
async def search(req: SearchRequest):
    """Buscar canal."""
    return tv.search(req.query)


# ─── Control Remoto ───────────────────────────────────────────

@app.post("/key")
async def send_key(req: KeyRequest):
    """Enviar keycode al dispositivo."""
    return tv.key(req.keycode)

@app.post("/volume/up")
async def vol_up():
    return tv.volume_up()

@app.post("/volume/down")
async def vol_down():
    return tv.volume_down()

@app.post("/volume/mute")
async def mute():
    return tv.mute()

@app.post("/media/playpause")
async def playpause():
    return tv.play_pause()


# ─── Capturas y Debug ─────────────────────────────────────────

@app.post("/screenshot")
async def screenshot():
    """Tomar captura de pantalla."""
    return tv.screenshot()

@app.get("/screenshot/latest")
async def latest_screenshot():
    """Descargar el último screenshot."""
    import os
    ss_dir = config.SCREENSHOTS_DIR
    files = sorted(ss_dir.glob("*.png"))
    if not files:
        raise HTTPException(404, "No hay screenshots")
    return FileResponse(str(files[-1]))

@app.post("/app/open")
async def open_app():
    """Abrir MGAndroid."""
    return tv.open_app()

@app.post("/app/restart")
async def restart_app():
    """Reiniciar MGAndroid."""
    return tv.restart_app()


# ─── Motor de Decisión (Nivel C) ─────────────────────────────

@app.post("/action")
async def smart_action(req: GoalRequest):
    """
    Acción inteligente: el motor decide cómo lograr el objetivo.

    Ejemplo:
        {"goal": "Poner ESPN HD"}
        {"goal": "Ir a películas"}
        {"goal": "Buscar FOX"}
    """
    try:
        result = engine.execute(req.goal, verify=req.verify)
        return result
    except Exception as e:
        raise HTTPException(500, str(e))


# ─── Home Assistant REST Commands ─────────────────────────────
# Estos endpoints usan GET para compatibilidad con HA rest_command

@app.get("/ha/live")
async def ha_live():
    return tv.live()

@app.get("/ha/channel/{name}")
async def ha_channel(name: str):
    return tv.channel(name)

@app.get("/ha/status")
async def ha_status():
    return tv.status()


# ─── Ejecutar ─────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app:app",
        host=config.API_HOST,
        port=config.API_PORT,
        reload=False,
    )
