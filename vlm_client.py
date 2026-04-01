"""VLM (Vision-Language Model) client for OCR and translation."""

import base64
import io
from typing import Optional

from openai import OpenAI
from PIL import Image

from config import Config


class VLMClient:
    """Client for interacting with the Qwen3-VL model."""

    def __init__(self):
        self.client = OpenAI(
            base_url=Config.VLM_API_BASE_URL,
            api_key=Config.VLM_API_KEY,
        )
        self.model = Config.VLM_MODEL_NAME

    def _encode_image(self, image: Image.Image) -> str:
        """Convert PIL Image to base64 string."""
        # Resize if too large
        max_size = Config.MAX_IMAGE_SIZE
        if image.width > max_size or image.height > max_size:
            ratio = min(max_size / image.width, max_size / image.height)
            new_size = (int(image.width * ratio), int(image.height * ratio))
            image = image.resize(new_size, Image.Resampling.LANCZOS)

        # Convert to RGB if necessary (handle RGBA, etc.)
        if image.mode != "RGB":
            image = image.convert("RGB")

        # Encode to base64
        buffered = io.BytesIO()
        image.save(buffered, format="JPEG", quality=75)
        return base64.b64encode(buffered.getvalue()).decode("utf-8")

    def analyze_image(self, image: Image.Image, prompt: str) -> Optional[str]:
        """
        Send an image to the VLM for analysis.

        Args:
            image: PIL Image to analyze
            prompt: The prompt/instruction for the model

        Returns:
            The model's response text, or None if failed
        """
        try:
            base64_image = self._encode_image(image)

            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ]

            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=2048,
                temperature=0.1,  # Lower for consistent translations
            )

            return response.choices[0].message.content

        except Exception as e:
            print(f"VLM API error: {e}")
            return None
