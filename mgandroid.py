"""
mgandroid.py - Controlador específico de MGAndroid.

Carga los IDs desde ids.yaml y proporciona métodos semánticos
para interactuar con la app.

Uso:
    from mgandroid import MGAndroidController
    mg = MGAndroidController()
    mg.connect()
    mg.open()
    mg.go_live()
    mg.go_movies()
    print(mg.current_channel())
"""

import time
import yaml
from loguru import logger
from pathlib import Path
from typing import Dict, List, Optional

from device import TVDevice, DeviceError
import config


class MGAndroidController:
    """
    Controlador de alto nivel para MGAndroid.

    Usa los resource-ids del ids.yaml para navegar
    la app de forma determinística.
    """

    def __init__(self, device: TVDevice = None, ids_file: str = None):
        """
        Args:
            device: Instancia de TVDevice (crea una si no se da).
            ids_file: Ruta al archivo ids.yaml.
        """
        self.device = device or TVDevice()
        self.ids = self._load_ids(ids_file or config.IDS_FILE)
        self.package = self.ids.get("package", config.PACKAGE)

    def _load_ids(self, path: str) -> dict:
        """Carga el mapa de IDs desde YAML."""
        with open(path, "r", encoding="utf-8") as f:
            ids = yaml.safe_load(f)
        logger.info(f"IDs cargados: {path}")
        return ids

    # ─── Helpers para acceder a IDs ───────────────────────────────

    def _id(self, section: str, key: str) -> str:
        """Obtiene un resource-id del mapa."""
        parts = section.split(".")
        current = self.ids
        for part in parts:
            current = current.get(part, {})
        return current.get(key, "")

    @property
    def home_ids(self):
        return self.ids.get("home", {})

    @property
    def live_ids(self):
        return self.ids.get("live", {})

    @property
    def program_ids(self):
        return self.ids.get("program", {})

    @property
    def vod_ids(self):
        return self.ids.get("vod", {})

    @property
    def texts(self):
        return self.ids.get("texts", {})

    # ─── Conexión ─────────────────────────────────────────────────

    def connect(self) -> bool:
        """Conecta al TV Box."""
        return self.device.connect()

    # ─── Ciclo de vida de la app ──────────────────────────────────

    def open(self, wait: float = 5.0):
        """Abre MGAndroid y espera a que cargue."""
        logger.info("Abriendo MGAndroid...")
        self.device.open_app(self.package)
        time.sleep(wait)
        # Esperar a que aparezca el logo o las categorías
        self.device.wait_for_id(self.home_ids["logo"], timeout=15)
        logger.info("MGAndroid lista.")

    def close(self):
        """Cierra MGAndroid."""
        self.device.close_app(self.package)

    def restart(self, wait: float = 5.0):
        """Reinicia la app."""
        self.close()
        time.sleep(1)
        self.open(wait=wait)

    def is_running(self) -> bool:
        """Verifica si la app está activa."""
        return self.device.is_app_running(self.package)

    # ─── Navegación Principal (Home) ──────────────────────────────

    def go_live(self, wait: float = 3.0) -> bool:
        """Navega a la sección VIVO (TV en vivo)."""
        return self._go_category("live", wait)

    def go_series(self, wait: float = 3.0) -> bool:
        """Navega a SERIE."""
        return self._go_category("series", wait)

    def go_movies(self, wait: float = 3.0) -> bool:
        """Navega a PELÍCULA."""
        return self._go_category("movies", wait)

    def go_anime(self, wait: float = 3.0) -> bool:
        """Navega a ANIME."""
        return self._go_category("anime", wait)

    def go_special(self, wait: float = 3.0) -> bool:
        """Navega a ESPECIAL."""
        return self._go_category("special", wait)

    def _go_category(self, category_key: str, wait: float) -> bool:
        """
        Navega a una categoría del home.

        Busca por resource-id + texto de la categoría.
        """
        text = self.texts.get("categories", {}).get(category_key)
        if not text:
            logger.error(f"Categoría desconocida: {category_key}")
            return False

        cat_id = self.home_ids.get("category_name")
        success = self.device.click_id_text(cat_id, text, timeout=5)

        if not success:
            # Fallback: buscar solo por texto
            success = self.device.click_text(text, timeout=5)

        if success:
            logger.info(f"Navegado a: {text}")
            time.sleep(wait)
        return success

    # ─── Acciones rápidas (Home) ──────────────────────────────────

    def open_settings(self) -> bool:
        """Abre Ajustes."""
        return self.device.click_id(self.home_ids["settings"])

    def open_history(self) -> bool:
        """Abre Historial."""
        return self.device.click_id(self.home_ids["history"])

    def open_favorites(self) -> bool:
        """Abre Favoritos."""
        return self.device.click_id(self.home_ids["favorites"])

    # ─── TV en Vivo ───────────────────────────────────────────────

    def current_channel(self) -> Optional[str]:
        """Obtiene el nombre del canal actual."""
        return self.device.get_text(self.live_ids["title"])

    def current_speed(self) -> Optional[str]:
        """Obtiene la velocidad de red."""
        return self.device.get_text(self.live_ids["speed"])

    def channel_up(self, wait: float = 2.0):
        """Canal siguiente."""
        self.device.dpad_up()
        time.sleep(wait)

    def channel_down(self, wait: float = 2.0):
        """Canal anterior."""
        self.device.dpad_down()
        time.sleep(wait)

    # ─── Panel de canales ─────────────────────────────────────────

    def open_channel_panel(self) -> bool:
        """
        Abre el panel de canales en la vista de TV en vivo.

        Presiona OK para abrir/cerrar el panel.
        """
        self.device.dpad_center()
        time.sleep(2)
        # Verificar que se abrió (program_view visible)
        return self.device.exists_id(self.program_ids["view"])

    def select_channel_category(self, category_name: str) -> bool:
        """
        Selecciona una categoría del menú lateral de canales.

        Args:
            category_name: "Lista", "Copa Mundial", "NBA PASS", etc.
        """
        menu_ids = self.program_ids.get("menu", {})
        name_id = menu_ids.get("name")

        # Buscar por ID + texto
        success = self.device.click_id_text(name_id, category_name)
        if not success:
            success = self.device.click_text(category_name)

        if success:
            logger.info(f"Categoría seleccionada: {category_name}")
            time.sleep(2)
        return success

    def get_visible_channels(self) -> List[Dict]:
        """
        Obtiene los canales visibles en el panel derecho.

        Returns:
            Lista de dicts con: number, name, epg, favorite, playing.
        """
        ch_ids = self.program_ids.get("channels", {})

        # Obtener todos los nombres de canales
        names = self.device.get_elements_by_id(ch_ids["channel_name"])
        numbers = self.device.get_elements_by_id(ch_ids["channel_number"])

        channels = []
        for i, name_info in enumerate(names):
            # Filtrar: solo los del panel derecho (bounds.left > 300)
            bounds = name_info.get("bounds", {})
            if bounds.get("left", 0) < 300:
                continue  # Es del menú lateral, no de la lista

            ch = {
                "name": name_info.get("text", ""),
                "number": numbers[i].get("text", "") if i < len(numbers) else "",
                "selected": name_info.get("selected", False),
                "focused": name_info.get("focused", False),
            }
            channels.append(ch)

        return channels

    def click_channel(self, channel_name: str) -> bool:
        """
        Hace click en un canal específico de la lista.

        Args:
            channel_name: Nombre del canal (ej: "ESPN HD").
        """
        ch_ids = self.program_ids.get("channels", {})
        return self.device.click_id_text(ch_ids["channel_name"], channel_name)

    def search_channel(self, query: str) -> bool:
        """
        Busca un canal en el campo de búsqueda.

        Args:
            query: Texto a buscar.
        """
        search_ids = self.program_ids.get("search", {})

        # Click en el campo de búsqueda
        if self.device.click_id(search_ids["input"]):
            time.sleep(0.5)
            self.device.type_text(query)
            time.sleep(1)
            self.device.enter()
            time.sleep(2)
            return True
        return False

    # ─── VOD (Películas/Series) ───────────────────────────────────

    def search_vod(self, query: str) -> bool:
        """Busca contenido VOD."""
        # TODO: implementar búsqueda VOD
        logger.info(f"Buscando VOD: {query}")
        return False

    def play_first_result(self) -> bool:
        """Reproduce el primer resultado visible."""
        return self.device.click_id(self.vod_ids.get("play_btn", ""))

    # ─── Info / Estado ────────────────────────────────────────────

    def version(self) -> Optional[str]:
        """Versión de la app."""
        return self.device.get_text(self.home_ids["version"])

    def status(self) -> Dict[str, Any]:
        """Estado completo de la app."""
        return {
            "running": self.is_running(),
            "version": self.version(),
            "channel": self.current_channel(),
            "speed": self.current_speed(),
        }

    def is_on_home(self) -> bool:
        """Verifica si estamos en el home."""
        return self.device.exists_id(self.home_ids["logo"])

    def ensure_home(self):
        """Vuelve al home si no está ahí."""
        if not self.is_on_home():
            self.device.back()
            time.sleep(1)
            if not self.is_on_home():
                self.device.back()
                time.sleep(1)
                if not self.is_on_home():
                    self.restart()

    # ─── Utilidades ───────────────────────────────────────────────

    def screenshot(self, filename: str = None) -> str:
        """Captura de pantalla."""
        return self.device.screenshot(filename)

    def back(self):
        """Presiona back."""
        self.device.back()

    def __repr__(self):
        return f"MGAndroidController({self.device})"
