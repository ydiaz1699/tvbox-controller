"""
vision.py - Motor de Computer Vision (Nivel 4).

Usa OpenCV para detectar elementos visuales (iconos, botones)
cuando no hay texto ni resource-id disponible.

Uso:
    from vision import VisionEngine
    cv = VisionEngine()
    result = cv.find_element(screenshot, "play_button")
"""

from loguru import logger
from typing import Dict, Optional
from PIL import Image
from pathlib import Path
import numpy as np

import config


class VisionEngine:
    """Motor de Computer Vision para detección de elementos."""

    # Templates de iconos conocidos (se agregan dinámicamente)
    TEMPLATES_DIR = config.BASE_DIR / "templates"

    def __init__(self):
        self._cv2 = None
        self._templates = {}
        self._ensure_templates_dir()

    def _ensure_templates_dir(self):
        """Crea el directorio de templates si no existe."""
        self.TEMPLATES_DIR.mkdir(exist_ok=True)

    def _init_cv2(self):
        """Lazy import de OpenCV."""
        if self._cv2 is None:
            try:
                import cv2
                self._cv2 = cv2
            except ImportError:
                raise ImportError(
                    "opencv-python no instalado. "
                    "pip install opencv-python-headless"
                )

    def find_element(self, image: Image.Image, element_name: str,
                     threshold: float = 0.7) -> Optional[Dict]:
        """
        Busca un elemento visual en la imagen usando template matching.

        Args:
            image: PIL Image del screenshot.
            element_name: Nombre del template a buscar.
            threshold: Umbral de confianza (0-1).

        Returns:
            Dict con center, confidence, o None.
        """
        self._init_cv2()
        cv2 = self._cv2

        # Cargar template
        template = self._load_template(element_name)
        if template is None:
            logger.warning(f"Template no encontrado: {element_name}")
            return None

        # Convertir a grayscale
        img_gray = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
        tpl_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)

        # Template matching
        result = cv2.matchTemplate(img_gray, tpl_gray, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

        if max_val >= threshold:
            h, w = tpl_gray.shape
            cx = max_loc[0] + w // 2
            cy = max_loc[1] + h // 2

            return {
                "center": (cx, cy),
                "confidence": float(max_val),
                "bounds": {
                    "x1": max_loc[0],
                    "y1": max_loc[1],
                    "x2": max_loc[0] + w,
                    "y2": max_loc[1] + h,
                },
            }

        return None

    def _load_template(self, name: str) -> Optional[np.ndarray]:
        """Carga un template desde el directorio."""
        self._init_cv2()

        if name in self._templates:
            return self._templates[name]

        # Buscar archivo
        for ext in [".png", ".jpg"]:
            path = self.TEMPLATES_DIR / f"{name}{ext}"
            if path.exists():
                tpl = self._cv2.imread(str(path))
                self._templates[name] = tpl
                return tpl

        return None

    def save_template(self, image: Image.Image, name: str,
                      x1: int, y1: int, x2: int, y2: int):
        """
        Recorta y guarda una región como template.

        Útil para "enseñarle" nuevos iconos al bot.

        Args:
            image: Screenshot completo.
            name: Nombre del template.
            x1, y1, x2, y2: Región a recortar.
        """
        cropped = image.crop((x1, y1, x2, y2))
        path = self.TEMPLATES_DIR / f"{name}.png"
        cropped.save(str(path))
        logger.info(f"Template guardado: {path}")

        # Invalidar cache
        if name in self._templates:
            del self._templates[name]

    def detect_buttons(self, image: Image.Image,
                       min_area: int = 500) -> list:
        """
        Detecta regiones que parecen botones (contornos rectangulares).

        Returns:
            Lista de bounds de posibles botones.
        """
        self._init_cv2()
        cv2 = self._cv2

        img = np.array(image)
        gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)

        # Detectar bordes
        edges = cv2.Canny(gray, 50, 150)

        # Encontrar contornos
        contours, _ = cv2.findContours(
            edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        buttons = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < min_area:
                continue

            # Aproximar a rectángulo
            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)

            if len(approx) == 4:  # Es rectangular
                x, y, w, h = cv2.boundingRect(approx)
                buttons.append({
                    "bounds": {"x1": x, "y1": y, "x2": x+w, "y2": y+h},
                    "center": (x + w//2, y + h//2),
                    "area": area,
                })

        return sorted(buttons, key=lambda b: b["area"], reverse=True)
