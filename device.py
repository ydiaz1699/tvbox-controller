"""
device.py - Capa de abstracción del dispositivo Android con uiautomator2.

Proporciona conexión directa al TV Box via ADB over TCP.
Usa uiautomator2 para interactuar con la UI por resource-id/texto.

Uso:
    from device import TVDevice
    tv = TVDevice("192.168.1.50")
    tv.connect()
    tv.click_id("com.android.mgandroid:id/iv_setting")
    tv.click_text("VIVO")
"""

import time
import uiautomator2 as u2
from loguru import logger
from pathlib import Path
from typing import Optional, Dict, Any

import config


class DeviceError(Exception):
    """Error de comunicación con el dispositivo."""
    pass


class TVDevice:
    """
    Abstracción del TV Box Android via uiautomator2.

    Combina:
    - uiautomator2 para búsqueda por ID/texto y tap
    - ADB para keycodes y gestión de apps
    """

    def __init__(self, ip: str = None, serial: str = None):
        """
        Args:
            ip: IP del TV Box (usa DEVICE_IP de config si no se da).
            serial: Serial completo "IP:PORT" (override de ip).
        """
        self.ip = ip or config.DEVICE_IP
        self.serial = serial or config.DEVICE_SERIAL
        self.device: Optional[u2.Device] = None
        self._connected = False

    # ─── Conexión ─────────────────────────────────────────────────

    def connect(self) -> bool:
        """
        Conecta al dispositivo via uiautomator2.

        Returns:
            True si la conexión fue exitosa.

        Raises:
            DeviceError si no puede conectar.
        """
        try:
            logger.info(f"Conectando a {self.serial}...")
            self.device = u2.connect(self.serial)
            info = self.device.info
            logger.info(
                f"Conectado: {info.get('productName', 'unknown')} "
                f"(SDK {info.get('sdkInt', '?')})"
            )
            self._connected = True
            return True
        except Exception as e:
            raise DeviceError(
                f"No se pudo conectar a {self.serial}: {e}\n"
                f"Verifica: adb connect {self.serial}"
            )

    @property
    def is_connected(self) -> bool:
        """Verifica si el dispositivo está accesible."""
        if not self._connected or not self.device:
            return False
        try:
            self.device.info
            return True
        except:
            self._connected = False
            return False

    def ensure_connected(self):
        """Reconecta si es necesario."""
        if not self.is_connected:
            self.connect()

    def info(self) -> Dict[str, Any]:
        """Información del dispositivo."""
        self.ensure_connected()
        info = self.device.info
        wlan = self.device.shell("ip addr show wlan0").output
        return {
            "model": self.device.shell("getprop ro.product.model").output.strip(),
            "android": self.device.shell("getprop ro.build.version.release").output.strip(),
            "sdk": info.get("sdkInt"),
            "screen": f"{info.get('displayWidth')}x{info.get('displayHeight')}",
            "ip": self.ip,
        }

    # ─── Búsqueda y Click por Resource-ID ─────────────────────────

    def click_id(self, resource_id: str, timeout: float = None) -> bool:
        """
        Busca un elemento por resource-id y hace click.

        Args:
            resource_id: ID completo (com.android.mgandroid:id/xxx).
            timeout: Segundos a esperar que aparezca.

        Returns:
            True si se encontró y clickeó.
        """
        self.ensure_connected()
        timeout = timeout or config.LOAD_TIMEOUT

        elem = self.device(resourceId=resource_id)
        if elem.wait(timeout=timeout):
            elem.click()
            logger.info(f"Click ID: {resource_id.split('/')[-1]}")
            time.sleep(config.CLICK_WAIT)
            return True
        else:
            logger.warning(f"ID no encontrado: {resource_id}")
            return False

    def click_text(self, text: str, timeout: float = None) -> bool:
        """
        Busca un elemento por texto visible y hace click.

        Args:
            text: Texto exacto del elemento.
            timeout: Segundos a esperar.

        Returns:
            True si se encontró y clickeó.
        """
        self.ensure_connected()
        timeout = timeout or config.LOAD_TIMEOUT

        elem = self.device(text=text)
        if elem.wait(timeout=timeout):
            elem.click()
            logger.info(f"Click texto: '{text}'")
            time.sleep(config.CLICK_WAIT)
            return True
        else:
            logger.warning(f"Texto no encontrado: '{text}'")
            return False

    def click_text_contains(self, text: str, timeout: float = None) -> bool:
        """Busca por texto parcial (contiene)."""
        self.ensure_connected()
        timeout = timeout or config.LOAD_TIMEOUT

        elem = self.device(textContains=text)
        if elem.wait(timeout=timeout):
            elem.click()
            logger.info(f"Click textContains: '{text}'")
            time.sleep(config.CLICK_WAIT)
            return True
        return False

    def click_id_text(self, resource_id: str, text: str, timeout: float = None) -> bool:
        """
        Busca por ID + texto combinados (más preciso).

        Args:
            resource_id: Resource ID del elemento.
            text: Texto que debe tener.
        """
        self.ensure_connected()
        timeout = timeout or config.LOAD_TIMEOUT

        elem = self.device(resourceId=resource_id, text=text)
        if elem.wait(timeout=timeout):
            elem.click()
            logger.info(f"Click ID+texto: {resource_id.split('/')[-1]}='{text}'")
            time.sleep(config.CLICK_WAIT)
            return True
        return False

    # ─── Lectura de elementos ─────────────────────────────────────

    def get_text(self, resource_id: str, timeout: float = 5) -> Optional[str]:
        """Obtiene el texto de un elemento por ID."""
        self.ensure_connected()
        elem = self.device(resourceId=resource_id)
        if elem.wait(timeout=timeout):
            return elem.get_text()
        return None

    def exists_id(self, resource_id: str) -> bool:
        """Verifica si un elemento existe en pantalla."""
        self.ensure_connected()
        return self.device(resourceId=resource_id).exists(timeout=2)

    def exists_text(self, text: str) -> bool:
        """Verifica si un texto existe en pantalla."""
        self.ensure_connected()
        return self.device(text=text).exists(timeout=2)

    def get_elements_by_id(self, resource_id: str) -> list:
        """
        Obtiene todos los elementos con un resource-id.

        Returns:
            Lista de dicts con info de cada elemento.
        """
        self.ensure_connected()
        elements = []
        selector = self.device(resourceId=resource_id)
        count = selector.count
        for i in range(count):
            elem = selector[i]
            info = elem.info
            elements.append({
                "text": info.get("text", ""),
                "bounds": info.get("bounds", {}),
                "selected": info.get("selected", False),
                "focused": info.get("focused", False),
            })
        return elements

    # ─── Keycodes (control remoto) ────────────────────────────────

    def key(self, keycode: int):
        """Envía un keyevent."""
        self.ensure_connected()
        self.device.press(keycode)

    def back(self):
        self.device.press("back")

    def home(self):
        self.device.press("home")

    def enter(self):
        self.device.press("enter")

    def dpad_up(self):
        self.key(19)

    def dpad_down(self):
        self.key(20)

    def dpad_left(self):
        self.key(21)

    def dpad_right(self):
        self.key(22)

    def dpad_center(self):
        self.key(23)

    def volume_up(self):
        self.key(24)

    def volume_down(self):
        self.key(25)

    def mute(self):
        self.key(164)

    def play_pause(self):
        self.key(85)

    # ─── Gestión de apps ──────────────────────────────────────────

    def open_app(self, package: str = None):
        """Abre una app por package name."""
        self.ensure_connected()
        package = package or config.PACKAGE
        self.device.app_start(package)
        logger.info(f"App abierta: {package}")
        time.sleep(config.DEFAULT_WAIT)

    def close_app(self, package: str = None):
        """Cierra una app."""
        self.ensure_connected()
        package = package or config.PACKAGE
        self.device.app_stop(package)
        logger.info(f"App cerrada: {package}")

    def is_app_running(self, package: str = None) -> bool:
        """Verifica si la app está en primer plano."""
        self.ensure_connected()
        package = package or config.PACKAGE
        current = self.device.app_current()
        return current.get("package") == package

    # ─── Screenshots ──────────────────────────────────────────────

    def screenshot(self, filename: str = None) -> str:
        """
        Toma captura de pantalla.

        Args:
            filename: Nombre del archivo (sin path).

        Returns:
            Ruta completa del screenshot guardado.
        """
        self.ensure_connected()
        if filename is None:
            filename = f"screen_{int(time.time())}.png"

        path = config.SCREENSHOTS_DIR / filename
        img = self.device.screenshot()
        img.save(str(path))
        logger.info(f"Screenshot: {path}")
        return str(path)

    def get_screenshot_pil(self):
        """Retorna el screenshot como objeto PIL Image."""
        self.ensure_connected()
        return self.device.screenshot()

    # ─── XML Dump ─────────────────────────────────────────────────

    def dump_xml(self, filename: str = None) -> str:
        """
        Obtiene el XML de la UI actual.

        Returns:
            Contenido XML como string.
        """
        self.ensure_connected()
        xml = self.device.dump_hierarchy()

        if filename:
            path = config.DUMPS_DIR / filename
            with open(path, "w", encoding="utf-8") as f:
                f.write(xml)
            logger.info(f"Dump: {path}")

        return xml

    # ─── Input de texto ───────────────────────────────────────────

    def type_text(self, text: str):
        """Escribe texto en el campo activo."""
        self.ensure_connected()
        self.device.send_keys(text)

    def clear_text(self, resource_id: str):
        """Limpia un campo de texto."""
        self.ensure_connected()
        elem = self.device(resourceId=resource_id)
        if elem.exists(timeout=3):
            elem.clear_text()

    # ─── Swipe / Scroll ───────────────────────────────────────────

    def swipe_up(self):
        """Scroll hacia abajo (swipe up)."""
        self.ensure_connected()
        self.device.swipe_ext("up", scale=0.5)

    def swipe_down(self):
        """Scroll hacia arriba (swipe down)."""
        self.ensure_connected()
        self.device.swipe_ext("down", scale=0.5)

    def swipe_left(self):
        self.ensure_connected()
        self.device.swipe_ext("left", scale=0.5)

    def swipe_right(self):
        self.ensure_connected()
        self.device.swipe_ext("right", scale=0.5)

    # ─── Esperas ──────────────────────────────────────────────────

    def wait_for_id(self, resource_id: str, timeout: float = None) -> bool:
        """Espera a que un elemento aparezca."""
        self.ensure_connected()
        timeout = timeout or config.LOAD_TIMEOUT
        return self.device(resourceId=resource_id).wait(timeout=timeout)

    def wait_for_text(self, text: str, timeout: float = None) -> bool:
        """Espera a que un texto aparezca."""
        self.ensure_connected()
        timeout = timeout or config.LOAD_TIMEOUT
        return self.device(text=text).wait(timeout=timeout)

    def sleep(self, seconds: float):
        """Pausa."""
        time.sleep(seconds)

    # ─── Utilidades ───────────────────────────────────────────────

    def tap(self, x: int, y: int):
        """Tap en coordenadas (fallback)."""
        self.ensure_connected()
        self.device.click(x, y)

    def long_press(self, x: int, y: int, duration: float = 1.0):
        """Long press en coordenadas."""
        self.ensure_connected()
        self.device.long_click(x, y, duration)

    def __repr__(self):
        status = "connected" if self._connected else "disconnected"
        return f"TVDevice({self.serial}, {status})"
