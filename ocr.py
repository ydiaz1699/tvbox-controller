"""
ocr.py - Motor OCR (Nivel 3 del Decision Engine).

Usa PaddleOCR para detectar texto en screenshots cuando
uiautomator2 no puede leer los elementos.

Uso:
    from ocr import OCREngine
    ocr = OCREngine()
    result = ocr.find_text(pil_image, "ESPN")
    if result:
        print(result["center"])  # (x, y)
"""

from loguru import logger
from typing import Dict, List, Optional
from PIL import Image
import numpy as np

import config


class OCREngine:
    """Motor OCR para detección de texto en pantalla."""

    def __init__(self, lang: str = None):
        self.lang = lang or config.OCR_LANG
        self._paddle = None
        self._initialized = False

    def _init_ocr(self):
        """Inicializa PaddleOCR (lazy loading)."""
        if self._initialized:
            return

        try:
            from paddleocr import PaddleOCR
            self._paddle = PaddleOCR(
                use_angle_cls=True,
                lang=self.lang,
                show_log=False,
            )
            self._initialized = True
            logger.info("PaddleOCR inicializado.")
        except ImportError:
            raise ImportError(
                "paddleocr no instalado. "
                "pip install paddleocr paddlepaddle"
            )

    def find_text(self, image: Image.Image, target: str) -> Optional[Dict]:
        """
        Busca un texto en la imagen.

        Args:
            image: PIL Image (screenshot).
            target: Texto a buscar.

        Returns:
            Dict con center, bounds, confidence, o None.
        """
        self._init_ocr()

        # Convertir PIL a numpy
        img_array = np.array(image)

        # Ejecutar OCR
        results = self._paddle.ocr(img_array, cls=True)

        if not results or not results[0]:
            return None

        target_lower = target.lower()

        # Buscar coincidencia
        best_match = None
        best_conf = 0

        for line in results[0]:
            box, (text, confidence) = line[0], line[1]

            if target_lower in text.lower():
                if confidence > best_conf:
                    # Calcular centro del bounding box
                    xs = [p[0] for p in box]
                    ys = [p[1] for p in box]
                    cx = int(sum(xs) / len(xs))
                    cy = int(sum(ys) / len(ys))

                    best_match = {
                        "text": text,
                        "center": (cx, cy),
                        "bounds": {
                            "x1": int(min(xs)),
                            "y1": int(min(ys)),
                            "x2": int(max(xs)),
                            "y2": int(max(ys)),
                        },
                        "confidence": confidence,
                    }
                    best_conf = confidence

        return best_match

    def get_all_text(self, image: Image.Image) -> List[Dict]:
        """
        Extrae todo el texto visible en la imagen.

        Returns:
            Lista de dicts con text, center, bounds, confidence.
        """
        self._init_ocr()
        img_array = np.array(image)
        results = self._paddle.ocr(img_array, cls=True)

        texts = []
        if results and results[0]:
            for line in results[0]:
                box, (text, confidence) = line[0], line[1]
                xs = [p[0] for p in box]
                ys = [p[1] for p in box]

                texts.append({
                    "text": text,
                    "center": (int(sum(xs)/len(xs)), int(sum(ys)/len(ys))),
                    "bounds": {
                        "x1": int(min(xs)),
                        "y1": int(min(ys)),
                        "x2": int(max(xs)),
                        "y2": int(max(ys)),
                    },
                    "confidence": confidence,
                })

        return texts
