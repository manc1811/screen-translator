"""Configuration management for Screen Translator."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
env_path = Path(__file__).parent / ".env"
load_dotenv(env_path)


class Config:
    """Application configuration."""

    # VLM API Settings
    VLM_API_BASE_URL = os.getenv("VLM_API_BASE_URL", "http://difgpu01.tdc.otsuka-shokai.co.jp:9000/v1/")
    VLM_MODEL_NAME = os.getenv("VLM_MODEL_NAME", "Qwen/Qwen3-VL-235B-A22B-Instruct-FP8")
    VLM_API_KEY = os.getenv("VLM_API_KEY", "dummy")

    # Hotkey Settings
    HOTKEY_TRANSLATE_SCREEN = os.getenv("HOTKEY_TRANSLATE_SCREEN", "ctrl+shift+t")
    HOTKEY_TRANSLATE_REGION = os.getenv("HOTKEY_TRANSLATE_REGION", "ctrl+shift+r")
    HOTKEY_TOGGLE_DIRECTION = os.getenv("HOTKEY_TOGGLE_DIRECTION", "ctrl+shift+d")
    HOTKEY_QUIT = os.getenv("HOTKEY_QUIT", "ctrl+shift+q")

    # Translation Settings
    DEFAULT_DIRECTION = "en_to_ja"  # or "ja_to_en"
    MAX_IMAGE_SIZE = 1024  # Max dimension for images sent to VLM

    # UI Settings
    WINDOW_WIDTH = 450
    WINDOW_HEIGHT = 400
    WINDOW_OPACITY = 0.95


# Translation prompts
PROMPTS = {
    "en_to_ja": """You are an expert translator and OCR system.
Task: Extract all English text from this image and translate it to Japanese.

Instructions:
1. Carefully read all visible text in the image
2. Translate the text to natural Japanese
3. Maintain the original formatting where possible
4. If text is unclear, make your best interpretation

Output format:
---EXTRACTED---
[Original English text here]
---TRANSLATED---
[Japanese translation here]""",

    "ja_to_en": """You are an expert translator and OCR system.
Task: Extract all Japanese text from this image and translate it to English.

Instructions:
1. Carefully read all visible Japanese text in the image
2. Translate the text to natural English
3. Maintain the original formatting where possible
4. If text is unclear, make your best interpretation

Output format:
---EXTRACTED---
[Original Japanese text here]
---TRANSLATED---
[English translation here]"""
}
