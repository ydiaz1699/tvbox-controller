"""
llm_vision.py - Motor LLM Vision (Nivel 5).

Envía screenshots a un modelo de IA con visión (GPT-4o, Claude)
para que interprete la pantalla y determine dónde hacer click.

Es el fallback más potente pero más lento y costoso.
Solo se activa cuando los niveles 1-4 fallan.

Uso:
    from llm_vision import LLMVisionEngine
    llm = LLMVisionEngine()
    result = llm.find_and_click(screenshot, "ESPN HD")
"""

import base64
import io
import json
from loguru import logger
from typing import Dict, Optional
from PIL import Image

import config


class LLMVisionEngine:
    """Motor LLM con visión para interpretación de pantalla."""

    SYSTEM_PROMPT = """Eres un asistente que analiza screenshots de una app de TV Android (MGAndroid).

Tu tarea: dado un objetivo, indicar las coordenadas exactas (x, y) donde se debe hacer tap.

La pantalla tiene resolución {width}x{height}.

Responde SIEMPRE en JSON:
{{
    "success": true/false,
    "x": numero,
    "y": numero,
    "confidence": 0.0-1.0,
    "reasoning": "explicacion breve"
}}

Si no puedes determinar dónde hacer click, responde success=false."""

    def __init__(self):
        self.provider = config.LLM_PROVIDER
        self.api_key = config.LLM_API_KEY
        self.model = config.LLM_MODEL

        if not self.api_key:
            raise ValueError(
                "LLM_API_KEY no configurada. "
                "Set LLM_API_KEY env variable."
            )

    def find_and_click(self, image: Image.Image, target: str) -> Optional[Dict]:
        """
        Envía screenshot al LLM y pide coordenadas para el target.

        Args:
            image: PIL Image del screenshot.
            target: Qué buscar/clickear.

        Returns:
            Dict con x, y, confidence, reasoning, o None.
        """
        width, height = image.size

        # Convertir imagen a base64
        img_b64 = self._image_to_base64(image)

        # Construir prompt
        system = self.SYSTEM_PROMPT.format(width=width, height=height)
        user_msg = f"Objetivo: hacer click en '{target}'"

        # Llamar al LLM
        if self.provider == "openai":
            return self._call_openai(system, user_msg, img_b64)
        elif self.provider == "anthropic":
            return self._call_anthropic(system, user_msg, img_b64)
        else:
            logger.error(f"Provider no soportado: {self.provider}")
            return None

    def _image_to_base64(self, image: Image.Image) -> str:
        """Convierte PIL Image a base64 string."""
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode()

    def _call_openai(self, system: str, user_msg: str, img_b64: str) -> Optional[Dict]:
        """Llama a OpenAI GPT-4o con visión."""
        try:
            import openai
            client = openai.OpenAI(api_key=self.api_key)

            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": [
                        {"type": "text", "text": user_msg},
                        {"type": "image_url", "image_url": {
                            "url": f"data:image/png;base64,{img_b64}"
                        }},
                    ]},
                ],
                max_tokens=200,
                temperature=0,
            )

            text = response.choices[0].message.content
            return self._parse_response(text)

        except Exception as e:
            logger.error(f"OpenAI error: {e}")
            return None

    def _call_anthropic(self, system: str, user_msg: str, img_b64: str) -> Optional[Dict]:
        """Llama a Anthropic Claude con visión."""
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=self.api_key)

            response = client.messages.create(
                model=self.model,
                max_tokens=200,
                system=system,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": img_b64,
                        }},
                        {"type": "text", "text": user_msg},
                    ],
                }],
            )

            text = response.content[0].text
            return self._parse_response(text)

        except Exception as e:
            logger.error(f"Anthropic error: {e}")
            return None

    def _parse_response(self, text: str) -> Optional[Dict]:
        """Parsea la respuesta JSON del LLM."""
        try:
            # Limpiar markdown si hay
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]

            data = json.loads(text.strip())
            return data
        except (json.JSONDecodeError, IndexError):
            logger.warning(f"No se pudo parsear respuesta LLM: {text}")
            return None
