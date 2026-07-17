"""
actions.py - Acciones de alto nivel para el TV Box.

Proporciona funciones simples que se mapean directamente
a los endpoints de la API REST.

Uso:
    from actions import TVActions
    tv = TVActions()
    tv.live()
    tv.channel("ESPN HD")
    tv.favorite()
"""

import time
from loguru import logger
from typing import List, Dict, Optional

from mgandroid import MGAndroidController
import config


class TVActions:
    """
    Acciones de alto nivel para controlar el TV Box.

    Cada método corresponde a un endpoint REST.
    """

    def __init__(self, controller: MGAndroidController = None):
        self.mg = controller or MGAndroidController()

    def connect(self) -> Dict:
        """Conecta al dispositivo."""
        self.mg.connect()
        return {"status": "connected", **self.mg.device.info()}

    # ─── Navegación principal ─────────────────────────────────────

    def live(self) -> Dict:
        """Ir a TV en vivo."""
        self.mg.ensure_home()
        success = self.mg.go_live()
        return {"action": "live", "success": success}


    def series(self) -> Dict:
        """Ir a Series."""
        self.mg.ensure_home()
        success = self.mg.go_series()
        return {"action": "series", "success": success}

    def movies(self) -> Dict:
        """Ir a Películas."""
        self.mg.ensure_home()
        success = self.mg.go_movies()
        return {"action": "movies", "success": success}

    def anime(self) -> Dict:
        """Ir a Anime."""
        self.mg.ensure_home()
        success = self.mg.go_anime()
        return {"action": "anime", "success": success}

    def special(self) -> Dict:
        """Ir a Especial."""
        self.mg.ensure_home()
        success = self.mg.go_special()
        return {"action": "special", "success": success}


    # ─── Canales ──────────────────────────────────────────────────

    def channel(self, name: str) -> Dict:
        """Sintoniza un canal por nombre."""
        # Abrir panel si no está abierto
        if not self.mg.open_channel_panel():
            self.mg.open_channel_panel()
        success = self.mg.click_channel(name)
        return {"action": "channel", "name": name, "success": success}

    def channel_up(self) -> Dict:
        """Canal siguiente."""
        self.mg.channel_up()
        ch = self.mg.current_channel()
        return {"action": "channel_up", "channel": ch}

    def channel_down(self) -> Dict:
        """Canal anterior."""
        self.mg.channel_down()
        ch = self.mg.current_channel()
        return {"action": "channel_down", "channel": ch}

    def channel_list(self, category: str = "Lista") -> Dict:
        """Lista canales de una categoría."""
        if not self.mg.open_channel_panel():
            self.mg.open_channel_panel()
        self.mg.select_channel_category(category)
        channels = self.mg.get_visible_channels()
        return {
            "action": "channel_list",
            "category": category,
            "channels": channels,
            "count": len(channels),
        }
