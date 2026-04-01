"""Transparent overlay window for displaying translations."""

import logging
from typing import List, Optional
from dataclasses import dataclass

from PyQt6.QtCore import Qt, QRect, QTimer, pyqtSignal, QThread
from PyQt6.QtGui import QPainter, QColor, QFont, QFontMetrics, QPen, QBrush
from PyQt6.QtWidgets import QWidget, QApplication

from ocr_service import OCRService, TextRegion
from text_translator import TextTranslator
from screen_capture import capture_screen, capture_region

logger = logging.getLogger(__name__)


@dataclass
class TranslatedRegion:
    """A text region with translation."""
    original: str
    translated: str
    bbox: tuple  # (x, y, width, height)


class TranslationWorker(QThread):
    """Background worker for OCR and translation."""

    finished = pyqtSignal(list)  # List[TranslatedRegion]
    status_update = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(
        self,
        ocr_service: OCRService,
        translator: TextTranslator,
        direction: str,
        region: Optional[tuple] = None
    ):
        super().__init__()
        self.ocr_service = ocr_service
        self.translator = translator
        self.direction = direction
        self.region = region  # (x, y, w, h) or None for full screen

    def run(self):
        try:
            logger.info("TranslationWorker started")

            # Capture screen (using thread-safe functions)
            self.status_update.emit("Capturing screen...")
            logger.info(f"Capturing {'region' if self.region else 'full screen'}...")

            if self.region:
                x, y, w, h = self.region
                logger.info(f"Region: x={x}, y={y}, w={w}, h={h}")
                image = capture_region(x, y, w, h)
                offset_x, offset_y = x, y
            else:
                image = capture_screen()
                offset_x, offset_y = 0, 0

            if image is None:
                logger.error("Failed to capture screen - image is None")
                self.error.emit("Failed to capture screen")
                return

            logger.info(f"Captured image: {image.size}")

            # Detect text
            self.status_update.emit("Detecting text (OCR)...")
            logger.info("Running OCR...")
            text_regions = self.ocr_service.detect_and_group(image)
            logger.info(f"OCR found {len(text_regions)} text regions")

            if not text_regions:
                self.status_update.emit("No text detected")
                self.finished.emit([])
                return

            # Log detected texts
            for i, r in enumerate(text_regions):
                logger.debug(f"  Region {i}: '{r.text[:50]}...' at {r.bbox}")

            self.status_update.emit(f"Found {len(text_regions)} regions. Translating...")

            # Translate all texts
            texts = [r.text for r in text_regions]
            logger.info(f"Translating {len(texts)} texts, direction={self.direction}")
            translations = self.translator.translate_batch(texts, self.direction)
            logger.info(f"Translation complete, got {len(translations)} results")

            # Build results with offset applied
            results = []
            for region, translation in zip(text_regions, translations):
                if translation:
                    x, y, w, h = region.bbox
                    results.append(TranslatedRegion(
                        original=region.text,
                        translated=translation,
                        bbox=(x + offset_x, y + offset_y, w, h)
                    ))
                    logger.debug(f"  '{region.text[:30]}' -> '{translation[:30]}'")

            self.status_update.emit(f"Translated {len(results)} regions")
            logger.info(f"Worker finished with {len(results)} results")
            self.finished.emit(results)

        except Exception as e:
            logger.exception(f"TranslationWorker error: {e}")
            self.error.emit(str(e))


class TranslationOverlay(QWidget):
    """
    Transparent overlay that displays translations on screen.

    Features:
    - Click-through (doesn't block mouse events)
    - Semi-transparent background boxes
    - Translated text displayed below/near original
    """

    status_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()

        self.regions: List[TranslatedRegion] = []
        self.ocr_service: Optional[OCRService] = None
        self.translator: Optional[TextTranslator] = None
        self.worker: Optional[TranslationWorker] = None

        self.direction = "en_to_ja"
        self.is_active = False
        self.show_original = True

        self._setup_window()
        self._init_services()

    def _setup_window(self):
        """Configure the overlay window."""
        # Frameless, transparent, click-through, always on top
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool |
            Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        # Cover primary screen
        screen = QApplication.primaryScreen()
        self.setGeometry(screen.geometry())

        # Font for translations
        self.font = QFont("Arial", 11)
        self.font.setBold(True)

    def _init_services(self):
        """Initialize OCR and translation services."""
        self.status_changed.emit("Initializing services...")

        # Lazy load to avoid blocking
        QTimer.singleShot(100, self._load_services)

    def _load_services(self):
        """Load OCR and translation services."""
        logger.info("Loading services...")
        try:
            logger.info("Initializing OCR service...")
            self.ocr_service = OCRService(['en', 'ja'])
            logger.info("OCR service ready")

            logger.info("Initializing translator...")
            self.translator = TextTranslator()
            logger.info("Translator ready")

            self.status_changed.emit("Services ready")
            logger.info("All services loaded successfully")
        except Exception as e:
            logger.exception(f"Error loading services: {e}")
            self.status_changed.emit(f"Error loading services: {e}")

    def set_direction(self, direction: str):
        """Set translation direction."""
        self.direction = direction

    def toggle_original(self):
        """Toggle showing original text."""
        self.show_original = not self.show_original
        self.update()

    def refresh(self, region: Optional[tuple] = None):
        """
        Refresh translations for the screen.

        Args:
            region: Optional (x, y, w, h) to translate only a region
        """
        logger.info(f"Overlay.refresh called, region={region}")

        if not self.ocr_service:
            logger.error("OCR service not ready")
            self.status_changed.emit("OCR service not ready - please wait")
            return

        if not self.translator:
            logger.error("Translator not ready")
            self.status_changed.emit("Translator not ready - please wait")
            return

        if self.worker and self.worker.isRunning():
            logger.warning("Translation already in progress")
            self.status_changed.emit("Translation in progress...")
            return

        logger.info("Hiding overlay before capture...")
        # Hide overlay during capture
        self.hide()

        # Small delay to ensure overlay is hidden
        logger.info("Scheduling translation start...")
        QTimer.singleShot(100, lambda: self._start_translation(region))

    def _start_translation(self, region: Optional[tuple]):
        """Start translation worker."""
        logger.info(f"Starting translation worker, region={region}")

        self.worker = TranslationWorker(
            self.ocr_service,
            self.translator,
            self.direction,
            region
        )
        self.worker.finished.connect(self._on_translation_done)
        self.worker.status_update.connect(self._on_status_update)
        self.worker.error.connect(self._on_error)
        self.worker.start()
        logger.info("Translation worker started")

    def _on_translation_done(self, regions: List[TranslatedRegion]):
        """Handle translation completion."""
        logger.info(f"Translation done, got {len(regions)} regions")
        self.regions = regions
        if regions:
            self.is_active = True
            logger.info("Showing overlay with translations")
            self.show()
            self.update()
            self.status_changed.emit(f"Showing {len(regions)} translations")
        else:
            logger.info("No regions to display")
            self.status_changed.emit("No text found to translate")

    def _on_status_update(self, status: str):
        """Handle status updates."""
        logger.info(f"Status update: {status}")
        self.status_changed.emit(status)

    def _on_error(self, error: str):
        """Handle errors."""
        logger.error(f"Translation error: {error}")
        self.status_changed.emit(f"Error: {error}")

    def clear(self):
        """Clear all translations and hide overlay."""
        self.regions = []
        self.is_active = False
        self.hide()
        self.status_changed.emit("Overlay cleared")

    def paintEvent(self, event):
        """Paint the translation overlay."""
        if not self.regions:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(self.font)

        metrics = QFontMetrics(self.font)

        for region in self.regions:
            x, y, w, h = region.bbox

            # Calculate text dimensions
            trans_rect = metrics.boundingRect(
                QRect(0, 0, max(w, 200), 1000),
                Qt.TextFlag.TextWordWrap,
                region.translated
            )

            # Position: below the original text
            box_x = x
            box_y = y + h + 5
            box_w = max(trans_rect.width() + 16, w)
            box_h = trans_rect.height() + 10

            # Draw semi-transparent background
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(0, 0, 0, 200)))
            painter.drawRoundedRect(box_x, box_y, box_w, box_h, 5, 5)

            # Draw border
            painter.setPen(QPen(QColor(0, 150, 255), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(box_x, box_y, box_w, box_h, 5, 5)

            # Draw translated text
            painter.setPen(QColor(255, 255, 255))
            text_rect = QRect(box_x + 8, box_y + 5, box_w - 16, box_h - 10)
            painter.drawText(text_rect, Qt.TextFlag.TextWordWrap, region.translated)

            # Optionally draw indicator for original text position
            if self.show_original:
                painter.setPen(QPen(QColor(255, 200, 0, 150), 2, Qt.PenStyle.DashLine))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(x, y, w, h)

    def toggle(self):
        """Toggle overlay visibility."""
        if self.isVisible():
            self.hide()
            self.status_changed.emit("Overlay hidden")
        else:
            if self.regions:
                self.show()
                self.status_changed.emit("Overlay shown")
            else:
                self.status_changed.emit("No translations to show")
