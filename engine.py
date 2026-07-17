"""
engine.py - Motor de Decisión Multinivel.

Decide la mejor estrategia para ejecutar una acción:
  Nivel 1: resource-id (más rápido y confiable)
  Nivel 2: texto visible
  Nivel 3: OCR (cuando la UI no expone texto)
  Nivel 4: Computer Vision (buscar iconos)
  Nivel 5: LLM Vision (IA interpreta la pantalla)

Uso:
    from engine import DecisionEngine
    engine = DecisionEngine(controller)
    result = engine.execute("Poner ESPN HD")
"""

import time
from loguru import logger
from typing import Dict, Optional, Callable

from mgandroid import MGAndroidController
import config


class EngineResult:
    """Resultado de una ejecución del motor."""

    def __init__(self, success: bool, level: int, method: str,
                 details: str = "", confidence: float = 1.0):
        self.success = success
        self.level = level
        self.method = method
        self.details = details
        self.confidence = confidence

    def to_dict(self) -> Dict:
        return {
            "success": self.success,
            "level": self.level,
            "method": self.method,
            "details": self.details,
            "confidence": self.confidence,
        }


class DecisionEngine:
    """
    Motor de decisión multinivel para interactuar con el TV Box.

    Intenta cada nivel en orden hasta que uno funcione.
    """

    def __init__(self, controller: MGAndroidController = None):
        self.mg = controller or MGAndroidController()
        self.enabled_levels = config.ENGINE_LEVELS
        self._ocr = None
        self._vision = None

    # ─── Ejecución principal ──────────────────────────────────────

    def execute(self, goal: str, verify: bool = True) -> Dict:
        """
        Ejecuta un objetivo usando el nivel más apropiado.

        Args:
            goal: Descripción del objetivo (ej: "Poner ESPN HD").
            verify: Si verificar que la acción tuvo efecto.

        Returns:
            Dict con resultado de la ejecución.
        """
        logger.info(f"Engine: objetivo='{goal}'")

        # Parsear el objetivo en una acción
        action = self._parse_goal(goal)

        if action is None:
            return EngineResult(
                False, 0, "parse", "No se pudo interpretar el objetivo"
            ).to_dict()

        # Intentar cada nivel habilitado
        for level in self.enabled_levels:
            result = self._try_level(level, action)
            if result and result.success:
                logger.info(
                    f"  ✓ Nivel {level} ({result.method}): {result.details}"
                )
                if verify:
                    self._verify(action, result)
                return result.to_dict()
            elif result:
                logger.debug(
                    f"  ✗ Nivel {level} ({result.method}): {result.details}"
                )

        # Ningún nivel funcionó
        return EngineResult(
            False, 0, "all_failed",
            f"Ningún nivel pudo ejecutar: '{goal}'"
        ).to_dict()

    # ─── Parser de objetivos ──────────────────────────────────────

    def _parse_goal(self, goal: str) -> Optional[Dict]:
        """
        Interpreta un objetivo en lenguaje natural.

        Returns:
            Dict con: type, target, params
        """
        goal_lower = goal.lower().strip()

        # Navegación por secciones
        nav_map = {
            "vivo": ("navigate", "VIVO"),
            "live": ("navigate", "VIVO"),
            "tv en vivo": ("navigate", "VIVO"),
            "series": ("navigate", "SERIE"),
            "serie": ("navigate", "SERIE"),
            "peliculas": ("navigate", "PELÍCULA"),
            "películas": ("navigate", "PELÍCULA"),
            "pelicula": ("navigate", "PELÍCULA"),
            "película": ("navigate", "PELÍCULA"),
            "movies": ("navigate", "PELÍCULA"),
            "anime": ("navigate", "ANIME"),
            "especial": ("navigate", "ESPECIAL"),
            "special": ("navigate", "ESPECIAL"),
            "ajustes": ("action", "settings"),
            "settings": ("action", "settings"),
            "historial": ("action", "history"),
            "history": ("action", "history"),
            "favoritos": ("action", "favorites"),
            "favorites": ("action", "favorites"),
            "home": ("action", "home"),
            "inicio": ("action", "home"),
        }

        # Coincidencia exacta
        if goal_lower in nav_map:
            action_type, target = nav_map[goal_lower]
            return {"type": action_type, "target": target}

        # Prefijos
        prefixes = {
            "ir a ": "navigate",
            "go to ": "navigate",
            "abrir ": "action",
            "open ": "action",
            "poner ": "channel",
            "sintonizar ": "channel",
            "canal ": "channel",
            "channel ": "channel",
            "buscar ": "search",
            "search ": "search",
        }

        for prefix, action_type in prefixes.items():
            if goal_lower.startswith(prefix):
                target = goal[len(prefix):].strip()
                return {"type": action_type, "target": target}

        # Si no matchea nada, asumir que es un canal
        return {"type": "channel", "target": goal}

    # ─── Niveles de ejecución ─────────────────────────────────────

    def _try_level(self, level: int, action: Dict) -> Optional[EngineResult]:
        """Intenta ejecutar la acción en un nivel específico."""
        try:
            if level == 1:
                return self._level1_resource_id(action)
            elif level == 2:
                return self._level2_text(action)
            elif level == 3:
                return self._level3_ocr(action)
            elif level == 4:
                return self._level4_vision(action)
            elif level == 5:
                return self._level5_llm(action)
        except Exception as e:
            logger.error(f"  Error nivel {level}: {e}")
            return EngineResult(False, level, f"level{level}", str(e))
        return None

    # ─── Nivel 1: Resource-ID ─────────────────────────────────────

    def _level1_resource_id(self, action: Dict) -> EngineResult:
        """
        Busca por resource-id.

        El más rápido y confiable. Funciona en el 99% de los casos
        cuando la app no cambia de versión.
        """
        action_type = action["type"]
        target = action["target"]

        if action_type == "navigate":
            # Buscar la categoría por ID + texto
            cat_id = self.mg.home_ids.get("category_name")
            success = self.mg.device.click_id_text(cat_id, target, timeout=5)
            return EngineResult(success, 1, "resource_id", f"click {cat_id}={target}")

        elif action_type == "channel":
            # Buscar canal en la lista por ID + texto
            ch_id = self.mg.program_ids.get("channels", {}).get("channel_name")
            if ch_id:
                success = self.mg.device.click_id_text(ch_id, target, timeout=5)
                return EngineResult(success, 1, "resource_id", f"channel={target}")

        elif action_type == "action":
            # Acciones con ID directo
            id_map = {
                "settings": self.mg.home_ids.get("settings"),
                "history": self.mg.home_ids.get("history"),
                "favorites": self.mg.home_ids.get("favorites"),
            }
            res_id = id_map.get(target)
            if res_id:
                success = self.mg.device.click_id(res_id, timeout=5)
                return EngineResult(success, 1, "resource_id", f"click {target}")

        return EngineResult(False, 1, "resource_id", "no matching ID")

    # ─── Nivel 2: Texto ───────────────────────────────────────────

    def _level2_text(self, action: Dict) -> EngineResult:
        """
        Busca por texto visible (uiautomator2 text selector).

        Funciona cuando el resource-id no coincide pero el texto sí.
        """
        target = action["target"]

        # Intentar click por texto exacto
        success = self.mg.device.click_text(target, timeout=5)
        if success:
            return EngineResult(True, 2, "text", f"click text='{target}'")

        # Intentar con texto parcial
        success = self.mg.device.click_text_contains(target, timeout=3)
        if success:
            return EngineResult(True, 2, "text_contains", f"contains='{target}'")

        return EngineResult(False, 2, "text", f"'{target}' not found")

    # ─── Nivel 3: OCR ─────────────────────────────────────────────

    def _level3_ocr(self, action: Dict) -> EngineResult:
        """
        Usa OCR para encontrar texto en un screenshot.

        Útil cuando uiautomator2 no puede leer el texto
        (por ejemplo, en imágenes renderizadas).
        """
        if not config.OCR_ENABLED:
            return EngineResult(False, 3, "ocr", "OCR deshabilitado")

        target = action["target"]

        try:
            from ocr import OCREngine
            if self._ocr is None:
                self._ocr = OCREngine()

            # Tomar screenshot
            img = self.mg.device.get_screenshot_pil()

            # Buscar texto
            result = self._ocr.find_text(img, target)

            if result:
                x, y = result["center"]
                confidence = result["confidence"]
                self.mg.device.tap(x, y)
                time.sleep(config.CLICK_WAIT)
                return EngineResult(
                    True, 3, "ocr",
                    f"found '{target}' at ({x},{y}) conf={confidence:.2f}",
                    confidence
                )

        except ImportError:
            return EngineResult(False, 3, "ocr", "paddleocr no instalado")
        except Exception as e:
            return EngineResult(False, 3, "ocr", str(e))

        return EngineResult(False, 3, "ocr", f"'{target}' not found by OCR")

    # ─── Nivel 4: Computer Vision ─────────────────────────────────

    def _level4_vision(self, action: Dict) -> EngineResult:
        """
        Usa OpenCV para encontrar elementos visuales (iconos, botones).

        Útil para botones sin texto (solo icono).
        """
        try:
            from vision import VisionEngine
            if self._vision is None:
                self._vision = VisionEngine()

            img = self.mg.device.get_screenshot_pil()
            target = action["target"]

            result = self._vision.find_element(img, target)

            if result:
                x, y = result["center"]
                self.mg.device.tap(x, y)
                time.sleep(config.CLICK_WAIT)
                return EngineResult(
                    True, 4, "vision",
                    f"found at ({x},{y})",
                    result.get("confidence", 0.8)
                )

        except ImportError:
            return EngineResult(False, 4, "vision", "opencv no instalado")
        except Exception as e:
            return EngineResult(False, 4, "vision", str(e))

        return EngineResult(False, 4, "vision", "element not found")

    # ─── Nivel 5: LLM Vision ─────────────────────────────────────

    def _level5_llm(self, action: Dict) -> EngineResult:
        """
        Envía screenshot a un LLM con visión para que interprete
        la pantalla y diga dónde hacer click.

        Es el fallback más potente pero más lento y costoso.
        """
        if not config.LLM_ENABLED:
            return EngineResult(False, 5, "llm", "LLM deshabilitado")

        try:
            from llm_vision import LLMVisionEngine
            llm = LLMVisionEngine()

            img = self.mg.device.get_screenshot_pil()
            target = action["target"]

            result = llm.find_and_click(img, target)

            if result and result.get("success"):
                x, y = result["x"], result["y"]
                self.mg.device.tap(x, y)
                time.sleep(config.CLICK_WAIT)
                return EngineResult(
                    True, 5, "llm",
                    f"LLM: click ({x},{y}) - {result.get('reasoning', '')}",
                    result.get("confidence", 0.7)
                )

        except ImportError:
            return EngineResult(False, 5, "llm", "LLM module not available")
        except Exception as e:
            return EngineResult(False, 5, "llm", str(e))

        return EngineResult(False, 5, "llm", "LLM could not determine action")

    # ─── Verificación ─────────────────────────────────────────────

    def _verify(self, action: Dict, result: EngineResult):
        """
        Verifica que la acción tuvo efecto.

        Espera un momento y comprueba que la pantalla cambió.
        """
        # Por ahora, verificación básica
        time.sleep(1)
        # TODO: Comparar screenshots antes/después
        # TODO: Verificar que el elemento target desapareció o cambió
        pass

    def __repr__(self):
        return f"DecisionEngine(levels={self.enabled_levels})"
