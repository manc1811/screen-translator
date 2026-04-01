# Screen Translator

Real-time screen translation between **English** and **Japanese**, powered by OCR and a Vision-Language Model (VLM).

Capture any part of your screen, extract text automatically, and get instant translations overlaid directly on top — or in a clean floating panel.

---

## Features

- **Two display modes**
  - **Overlay Mode** — translations appear as semi-transparent boxes directly on your screen
  - **Panel Mode** — translations appear in a separate floating window with copy-to-clipboard support

- **Flexible capture**
  - Translate the entire screen with one hotkey
  - Select a specific region to translate

- **Bidirectional translation**
  - English to Japanese
  - Japanese to English
  - Toggle direction on the fly

- **Smart pipeline**
  - EasyOCR for text detection with bounding boxes
  - Qwen3-VL 235B for high-quality translation
  - Image preprocessing (contrast enhancement + sharpening) for better OCR accuracy
  - Translation caching to avoid redundant API calls
  - Parallel batch translation for speed

- **System tray integration** — minimize to tray, keeps running in the background

---

## Architecture

```
Screen Capture (mss)
       |
  Image Preprocessing (contrast + sharpen)
       |
  OCR Detection (EasyOCR) --> Text regions with bounding boxes
       |
  Text Grouping (line merging)
       |
  Batch Translation (Qwen3-VL via OpenAI API) --> with caching + parallel chunks
       |
  Display (PyQt6 overlay or panel)
```

---

## Quick Start

### 1. Clone

```bash
git clone https://github.com/manc1811/screen-translator.git
cd screen-translator
```

### 2. Create virtual environment

```bash
python -m venv venv

# Windows
.\venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

Create a `.env` file in the project root:

```env
VLM_API_BASE_URL=<your-vlm-api-endpoint>
VLM_MODEL_NAME=<your-model-name>
VLM_API_KEY=<your-api-key>

HOTKEY_TRANSLATE_SCREEN=ctrl+shift+t
HOTKEY_TRANSLATE_REGION=ctrl+shift+r
HOTKEY_TOGGLE_DIRECTION=ctrl+shift+d
HOTKEY_QUIT=ctrl+shift+q
```

The VLM endpoint must be OpenAI API-compatible (e.g., vLLM, Ollama, or any OpenAI-compatible server).

### 5. Run

```bash
# Overlay mode (default) — translations on screen
python main.py

# Panel mode — floating translation window
python main.py --panel
```

---

## Hotkeys

| Shortcut | Action |
|---|---|
| `Ctrl+Shift+T` | Translate full screen |
| `Ctrl+Shift+R` | Select region to translate |
| `Ctrl+Shift+D` | Toggle direction (EN <-> JA) |
| `Ctrl+Shift+Q` | Quit application |

All hotkeys are configurable via the `.env` file.

---

## Project Structure

```
screen_translator/
├── main.py                 # Entry point, CLI argument parsing
├── config.py               # Configuration & translation prompts
├── .env                    # Environment variables (not in git)
│
├── app.py                  # Panel mode UI (PyQt6)
├── app_overlay.py          # Overlay mode controller (PyQt6)
├── overlay_window.py       # Transparent overlay display
├── region_selector.py      # Interactive region selection widget
│
├── ocr_service.py          # EasyOCR text detection + grouping
├── text_translator.py      # Text-only batch translation with caching
├── translation_service.py  # Image-based OCR + translation pipeline
├── vlm_client.py           # VLM API client (OpenAI-compatible)
│
├── screen_capture.py       # Thread-safe screen capture (mss)
├── hotkey_manager.py       # Global hotkey listener (pynput)
│
├── requirements.txt        # Python dependencies
└── README.md
```

---

## Requirements

- **Python** 3.10+
- **OS**: Windows, Linux, or macOS (requires a display)
- **VLM Server**: Access to an OpenAI-compatible VLM endpoint (Qwen3-VL)

### Dependencies

| Package | Purpose |
|---|---|
| PyQt6 | GUI framework |
| EasyOCR | Text detection |
| OpenAI SDK | VLM API client |
| mss | Fast screen capture |
| Pillow | Image processing |
| pynput | Global hotkeys |
| python-dotenv | Environment config |
| NumPy | Array operations |

---

## Notes

- On first run, EasyOCR will download detection models (~100 MB). This requires internet access.
- The `.env` file contains API keys and is excluded from git via `.gitignore`.
- The VLM endpoint must be reachable from the machine running the app.
- If behind a proxy, set `HTTP_PROXY` / `HTTPS_PROXY` environment variables before installing packages or running the app.

---

## License

MIT
