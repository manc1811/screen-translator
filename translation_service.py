"""Translation service using VLM for OCR and translation."""

import re
from dataclasses import dataclass
from typing import Optional

from PIL import Image

from config import PROMPTS
from vlm_client import VLMClient


@dataclass
class TranslationResult:
    """Result of a translation operation."""
    extracted_text: str
    translated_text: str
    direction: str
    success: bool
    error: Optional[str] = None


class TranslationService:
    """Service for translating text in images."""

    def __init__(self):
        self.vlm_client = VLMClient()

    def _parse_response(self, response: str) -> tuple[str, str]:
        """Parse the VLM response to extract original and translated text."""
        extracted = ""
        translated = ""

        # Try to parse structured format
        extracted_match = re.search(
            r"---EXTRACTED---\s*\n(.*?)(?=---TRANSLATED---|$)",
            response,
            re.DOTALL | re.IGNORECASE
        )
        translated_match = re.search(
            r"---TRANSLATED---\s*\n(.*?)$",
            response,
            re.DOTALL | re.IGNORECASE
        )

        if extracted_match:
            extracted = extracted_match.group(1).strip()
        if translated_match:
            translated = translated_match.group(1).strip()

        # If parsing failed, use the whole response as translation
        if not translated:
            translated = response.strip()

        return extracted, translated

    def translate(self, image: Image.Image, direction: str = "en_to_ja") -> TranslationResult:
        """
        Translate text in an image.

        Args:
            image: PIL Image containing text to translate
            direction: "en_to_ja" or "ja_to_en"

        Returns:
            TranslationResult with extracted and translated text
        """
        if direction not in PROMPTS:
            return TranslationResult(
                extracted_text="",
                translated_text="",
                direction=direction,
                success=False,
                error=f"Invalid direction: {direction}"
            )

        prompt = PROMPTS[direction]
        response = self.vlm_client.analyze_image(image, prompt)

        if response is None:
            return TranslationResult(
                extracted_text="",
                translated_text="",
                direction=direction,
                success=False,
                error="Failed to get response from VLM"
            )

        extracted, translated = self._parse_response(response)

        return TranslationResult(
            extracted_text=extracted,
            translated_text=translated,
            direction=direction,
            success=True
        )

    @staticmethod
    def get_direction_label(direction: str) -> str:
        """Get human-readable label for translation direction."""
        labels = {
            "en_to_ja": "EN → JA",
            "ja_to_en": "JA → EN"
        }
        return labels.get(direction, direction)

    @staticmethod
    def toggle_direction(current: str) -> str:
        """Toggle between translation directions."""
        return "ja_to_en" if current == "en_to_ja" else "en_to_ja"
