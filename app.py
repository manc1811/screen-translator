"""Main PyQt6 application with floating translation panel."""

import sys
from typing import Optional

from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui import QIcon, QAction, QClipboard
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QTextEdit, QPushButton, QComboBox, QSystemTrayIcon,
    QMenu, QMessageBox, QFrame
)

from config import Config
from screen_capture import ScreenCapture
from translation_service import TranslationService, TranslationResult
from region_selector import RegionSelector
from hotkey_manager import HotkeyManager


class TranslationWorker(QThread):
    """Worker thread for translation to avoid blocking UI."""

    finished = pyqtSignal(TranslationResult)
    error = pyqtSignal(str)

    def __init__(self, service: TranslationService, image, direction: str):
        super().__init__()
        self.service = service
        self.image = image
        self.direction = direction

    def run(self):
        try:
            result = self.service.translate(self.image, self.direction)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class FloatingPanel(QMainWindow):
    """Floating translation panel that stays on top."""

    translate_screen_requested = pyqtSignal()
    translate_region_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.translation_service = TranslationService()
        self.screen_capture = ScreenCapture()
        self.region_selector = RegionSelector()
        self.hotkey_manager = HotkeyManager()
        self.worker: Optional[TranslationWorker] = None

        self.current_direction = Config.DEFAULT_DIRECTION

        self._setup_ui()
        self._setup_region_selector()
        self._setup_hotkeys()
        self._setup_tray()

    def _setup_ui(self):
        """Setup the user interface."""
        self.setWindowTitle("Screen Translator")
        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setFixedSize(Config.WINDOW_WIDTH, Config.WINDOW_HEIGHT)
        self.setWindowOpacity(Config.WINDOW_OPACITY)

        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)

        # Header with direction selector
        header = QHBoxLayout()
        title = QLabel("Screen Translator")
        title.setStyleSheet("font-size: 16px; font-weight: bold;")
        header.addWidget(title)
        header.addStretch()

        self.direction_combo = QComboBox()
        self.direction_combo.addItem("EN → JA", "en_to_ja")
        self.direction_combo.addItem("JA → EN", "ja_to_en")
        self.direction_combo.currentIndexChanged.connect(self._on_direction_changed)
        self.direction_combo.setFixedWidth(100)
        header.addWidget(self.direction_combo)
        layout.addLayout(header)

        # Separator
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(line)

        # Original text section
        orig_label = QLabel("Original:")
        orig_label.setStyleSheet("font-weight: bold; color: #666;")
        layout.addWidget(orig_label)

        self.original_text = QTextEdit()
        self.original_text.setReadOnly(True)
        self.original_text.setMaximumHeight(100)
        self.original_text.setPlaceholderText("Extracted text will appear here...")
        layout.addWidget(self.original_text)

        # Translation section
        trans_label = QLabel("Translation:")
        trans_label.setStyleSheet("font-weight: bold; color: #666;")
        layout.addWidget(trans_label)

        self.translated_text = QTextEdit()
        self.translated_text.setReadOnly(True)
        self.translated_text.setPlaceholderText("Translation will appear here...")
        layout.addWidget(self.translated_text)

        # Status label
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #888; font-size: 11px;")
        layout.addWidget(self.status_label)

        # Buttons
        buttons = QHBoxLayout()

        self.copy_btn = QPushButton("Copy")
        self.copy_btn.clicked.connect(self._copy_translation)
        self.copy_btn.setEnabled(False)
        buttons.addWidget(self.copy_btn)

        self.capture_btn = QPushButton("Capture Screen")
        self.capture_btn.clicked.connect(self._on_translate_screen)
        buttons.addWidget(self.capture_btn)

        self.region_btn = QPushButton("Select Region")
        self.region_btn.clicked.connect(self._on_translate_region)
        buttons.addWidget(self.region_btn)

        layout.addLayout(buttons)

        # Hotkey hints
        hints = QLabel(f"Hotkeys: {Config.HOTKEY_TRANSLATE_SCREEN} (screen) | {Config.HOTKEY_TRANSLATE_REGION} (region)")
        hints.setStyleSheet("color: #aaa; font-size: 10px;")
        hints.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hints)

        # Apply stylesheet
        self.setStyleSheet("""
            QMainWindow {
                background-color: #2b2b2b;
            }
            QLabel {
                color: #e0e0e0;
            }
            QTextEdit {
                background-color: #3c3c3c;
                color: #e0e0e0;
                border: 1px solid #555;
                border-radius: 4px;
                padding: 5px;
            }
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1084d8;
            }
            QPushButton:pressed {
                background-color: #006cbd;
            }
            QPushButton:disabled {
                background-color: #555;
                color: #888;
            }
            QComboBox {
                background-color: #3c3c3c;
                color: #e0e0e0;
                border: 1px solid #555;
                border-radius: 4px;
                padding: 5px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: #3c3c3c;
                color: #e0e0e0;
                selection-background-color: #0078d4;
            }
        """)

    def _setup_region_selector(self):
        """Setup region selector signals."""
        self.region_selector.region_selected.connect(self._on_region_selected)
        self.region_selector.selection_cancelled.connect(self._on_selection_cancelled)

    def _setup_hotkeys(self):
        """Register global hotkeys."""
        self.hotkey_manager.register(
            Config.HOTKEY_TRANSLATE_SCREEN,
            self._on_translate_screen
        )
        self.hotkey_manager.register(
            Config.HOTKEY_TRANSLATE_REGION,
            self._on_translate_region
        )
        self.hotkey_manager.register(
            Config.HOTKEY_TOGGLE_DIRECTION,
            self._toggle_direction
        )
        self.hotkey_manager.register(
            Config.HOTKEY_QUIT,
            self._quit_app
        )
        self.hotkey_manager.start()

    def _setup_tray(self):
        """Setup system tray icon."""
        self.tray = QSystemTrayIcon(self)
        # Use a default icon - you can replace with custom icon
        self.tray.setIcon(self.style().standardIcon(
            self.style().StandardPixmap.SP_ComputerIcon
        ))
        self.tray.setToolTip("Screen Translator")

        # Tray menu
        menu = QMenu()

        show_action = QAction("Show Panel", self)
        show_action.triggered.connect(self.show)
        menu.addAction(show_action)

        menu.addSeparator()

        screen_action = QAction(f"Capture Screen ({Config.HOTKEY_TRANSLATE_SCREEN})", self)
        screen_action.triggered.connect(self._on_translate_screen)
        menu.addAction(screen_action)

        region_action = QAction(f"Select Region ({Config.HOTKEY_TRANSLATE_REGION})", self)
        region_action.triggered.connect(self._on_translate_region)
        menu.addAction(region_action)

        menu.addSeparator()

        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self._quit_app)
        menu.addAction(quit_action)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        """Handle tray icon activation."""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show()
            self.activateWindow()

    def _on_direction_changed(self, index):
        """Handle direction combo change."""
        self.current_direction = self.direction_combo.currentData()

    def _toggle_direction(self):
        """Toggle translation direction."""
        current_index = self.direction_combo.currentIndex()
        new_index = 1 - current_index  # Toggle between 0 and 1
        self.direction_combo.setCurrentIndex(new_index)
        self.tray.showMessage(
            "Direction Changed",
            f"Now translating: {self.direction_combo.currentText()}",
            QSystemTrayIcon.MessageIcon.Information,
            1500
        )

    def _on_translate_screen(self):
        """Capture and translate full screen."""
        self._set_status("Capturing screen...")
        self._set_ui_busy(True)

        # Small delay to ensure panel is not captured
        QTimer.singleShot(100, self._do_capture_screen)

    def _do_capture_screen(self):
        """Perform screen capture after delay."""
        try:
            # Hide panel temporarily
            was_visible = self.isVisible()
            if was_visible:
                self.hide()

            # Capture
            QTimer.singleShot(50, lambda: self._capture_and_translate(was_visible))
        except Exception as e:
            self._set_status(f"Error: {e}")
            self._set_ui_busy(False)

    def _capture_and_translate(self, restore_visibility: bool):
        """Capture screen and start translation."""
        try:
            image = self.screen_capture.capture_full_screen()

            if restore_visibility:
                self.show()

            self._start_translation(image)
        except Exception as e:
            self._set_status(f"Capture error: {e}")
            self._set_ui_busy(False)
            if restore_visibility:
                self.show()

    def _on_translate_region(self):
        """Start region selection mode."""
        self._set_status("Select a region...")
        self.hide()
        QTimer.singleShot(100, self.region_selector.show)

    def _on_region_selected(self, x: int, y: int, width: int, height: int):
        """Handle region selection complete."""
        self.show()
        self._set_status("Capturing region...")
        self._set_ui_busy(True)

        try:
            image = self.screen_capture.capture_region(x, y, width, height)
            if image:
                self._start_translation(image)
            else:
                self._set_status("Failed to capture region")
                self._set_ui_busy(False)
        except Exception as e:
            self._set_status(f"Error: {e}")
            self._set_ui_busy(False)

    def _on_selection_cancelled(self):
        """Handle region selection cancelled."""
        self.show()
        self._set_status("Selection cancelled")

    def _start_translation(self, image):
        """Start translation in background thread."""
        self._set_status("Translating... (this may take a few seconds)")

        self.worker = TranslationWorker(
            self.translation_service,
            image,
            self.current_direction
        )
        self.worker.finished.connect(self._on_translation_complete)
        self.worker.error.connect(self._on_translation_error)
        self.worker.start()

    def _on_translation_complete(self, result: TranslationResult):
        """Handle translation completion."""
        self._set_ui_busy(False)

        if result.success:
            self.original_text.setText(result.extracted_text)
            self.translated_text.setText(result.translated_text)
            self._set_status("Translation complete")
            self.copy_btn.setEnabled(True)

            # Show notification
            self.tray.showMessage(
                "Translation Complete",
                result.translated_text[:100] + "..." if len(result.translated_text) > 100 else result.translated_text,
                QSystemTrayIcon.MessageIcon.Information,
                3000
            )
        else:
            self._set_status(f"Error: {result.error}")

    def _on_translation_error(self, error: str):
        """Handle translation error."""
        self._set_ui_busy(False)
        self._set_status(f"Error: {error}")

    def _copy_translation(self):
        """Copy translation to clipboard."""
        clipboard = QApplication.clipboard()
        clipboard.setText(self.translated_text.toPlainText())
        self._set_status("Copied to clipboard!")

    def _set_status(self, message: str):
        """Update status label."""
        self.status_label.setText(message)

    def _set_ui_busy(self, busy: bool):
        """Enable/disable UI during operations."""
        self.capture_btn.setEnabled(not busy)
        self.region_btn.setEnabled(not busy)
        self.direction_combo.setEnabled(not busy)

    def _quit_app(self):
        """Quit the application."""
        self.hotkey_manager.stop()
        self.screen_capture.close()
        QApplication.quit()

    def closeEvent(self, event):
        """Minimize to tray instead of closing."""
        event.ignore()
        self.hide()
        self.tray.showMessage(
            "Screen Translator",
            "Application minimized to tray. Use hotkeys or tray icon to access.",
            QSystemTrayIcon.MessageIcon.Information,
            2000
        )


def create_app():
    """Create and configure the application."""
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # Keep running in tray

    panel = FloatingPanel()
    panel.show()

    return app, panel


if __name__ == "__main__":
    app, panel = create_app()
    sys.exit(app.exec())
