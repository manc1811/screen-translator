"""Main application with overlay translation support."""

import sys
import logging
from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QSystemTrayIcon, QMenu, QFrame,
    QCheckBox, QMessageBox
)

from config import Config

# Setup logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


class OverlayController(QMainWindow):
    """Control panel for the translation overlay."""

    def __init__(self):
        super().__init__()
        logger.info("Initializing OverlayController...")

        self.overlay = None
        self.region_selector = None
        self.hotkey_manager = None
        self.current_direction = Config.DEFAULT_DIRECTION

        self._setup_ui()
        self._setup_tray()

        # Delayed initialization of heavy components
        QTimer.singleShot(100, self._delayed_init)

    def _delayed_init(self):
        """Initialize heavy components after UI is shown."""
        logger.info("Starting delayed initialization...")

        # Initialize overlay
        try:
            from overlay_window import TranslationOverlay
            self.overlay = TranslationOverlay()
            self.overlay.status_changed.connect(self._update_status)
            logger.info("Overlay initialized")
        except Exception as e:
            logger.error(f"Failed to initialize overlay: {e}")
            self._update_status(f"Overlay error: {e}")

        # Initialize region selector
        try:
            from region_selector import RegionSelector
            self.region_selector = RegionSelector()
            self.region_selector.region_selected.connect(self._on_region_selected)
            self.region_selector.selection_cancelled.connect(self._on_selection_cancelled)
            logger.info("Region selector initialized")
        except Exception as e:
            logger.error(f"Failed to initialize region selector: {e}")

        # Initialize hotkeys
        self._setup_hotkeys()

    def _setup_ui(self):
        """Setup the control panel UI."""
        self.setWindowTitle("Screen Translator - Overlay Mode")
        self.setWindowFlags(
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setFixedSize(380, 350)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(12)
        layout.setContentsMargins(15, 15, 15, 15)

        # Header
        title = QLabel("Screen Translator")
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        layout.addWidget(title)

        subtitle = QLabel("Overlay Mode - Translations appear on screen")
        subtitle.setStyleSheet("color: #888; font-size: 11px;")
        layout.addWidget(subtitle)

        # Separator
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(line)

        # Direction selector
        dir_layout = QHBoxLayout()
        dir_layout.addWidget(QLabel("Direction:"))
        self.direction_combo = QComboBox()
        self.direction_combo.addItem("English -> Japanese", "en_to_ja")
        self.direction_combo.addItem("Japanese -> English", "ja_to_en")
        self.direction_combo.currentIndexChanged.connect(self._on_direction_changed)
        dir_layout.addWidget(self.direction_combo)
        dir_layout.addStretch()
        layout.addLayout(dir_layout)

        # Options
        self.show_original_cb = QCheckBox("Highlight original text regions")
        self.show_original_cb.setChecked(True)
        self.show_original_cb.toggled.connect(self._on_toggle_original)
        layout.addWidget(self.show_original_cb)

        # Buttons
        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(8)

        self.translate_btn = QPushButton("Translate Full Screen")
        self.translate_btn.clicked.connect(self._translate_screen)
        self.translate_btn.setMinimumHeight(45)
        btn_layout.addWidget(self.translate_btn)

        self.region_btn = QPushButton("Translate Selected Region")
        self.region_btn.clicked.connect(self._select_region)
        self.region_btn.setMinimumHeight(40)
        btn_layout.addWidget(self.region_btn)

        btn_row = QHBoxLayout()
        self.toggle_btn = QPushButton("Toggle Overlay")
        self.toggle_btn.clicked.connect(self._toggle_overlay)
        btn_row.addWidget(self.toggle_btn)

        self.clear_btn = QPushButton("Clear")
        self.clear_btn.clicked.connect(self._clear_overlay)
        btn_row.addWidget(self.clear_btn)
        btn_layout.addLayout(btn_row)

        layout.addLayout(btn_layout)

        # Status
        self.status_label = QLabel("Initializing...")
        self.status_label.setStyleSheet(
            "color: #00ff00; font-size: 12px; padding: 8px; "
            "background-color: #1a1a1a; border-radius: 4px;"
        )
        self.status_label.setWordWrap(True)
        self.status_label.setMinimumHeight(40)
        layout.addWidget(self.status_label)

        # Hotkey hints
        hints = QLabel(
            f"Hotkeys:\n"
            f"  {Config.HOTKEY_TRANSLATE_SCREEN} - Translate screen\n"
            f"  {Config.HOTKEY_TRANSLATE_REGION} - Select region\n"
            f"  {Config.HOTKEY_TOGGLE_DIRECTION} - Toggle direction"
        )
        hints.setStyleSheet("color: #666; font-size: 10px; font-family: monospace;")
        layout.addWidget(hints)

        layout.addStretch()

        # Apply dark theme
        self.setStyleSheet("""
            QMainWindow {
                background-color: #2b2b2b;
            }
            QLabel {
                color: #e0e0e0;
            }
            QCheckBox {
                color: #e0e0e0;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
            }
            QPushButton {
                background-color: #0078d4;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
                font-size: 13px;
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
                padding: 5px 10px;
                min-width: 150px;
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

    def _setup_hotkeys(self):
        """Register global hotkeys."""
        logger.info("Setting up hotkeys...")

        try:
            from hotkey_manager import HotkeyManager
            self.hotkey_manager = HotkeyManager()

            self.hotkey_manager.register(
                Config.HOTKEY_TRANSLATE_SCREEN,
                self._translate_screen
            )
            logger.info(f"Registered hotkey: {Config.HOTKEY_TRANSLATE_SCREEN}")

            self.hotkey_manager.register(
                Config.HOTKEY_TRANSLATE_REGION,
                self._select_region
            )
            logger.info(f"Registered hotkey: {Config.HOTKEY_TRANSLATE_REGION}")

            self.hotkey_manager.register(
                Config.HOTKEY_TOGGLE_DIRECTION,
                self._toggle_direction
            )
            logger.info(f"Registered hotkey: {Config.HOTKEY_TOGGLE_DIRECTION}")

            self.hotkey_manager.register(
                Config.HOTKEY_QUIT,
                self._quit_app
            )
            logger.info(f"Registered hotkey: {Config.HOTKEY_QUIT}")

            self.hotkey_manager.start()
            logger.info("Hotkey listener started")
            self._update_status("Ready - hotkeys active")

        except Exception as e:
            logger.error(f"Failed to setup hotkeys: {e}")
            self._update_status(f"Hotkey error: {e}\nUse buttons instead.")

    def _setup_tray(self):
        """Setup system tray icon."""
        try:
            self.tray = QSystemTrayIcon(self)
            self.tray.setIcon(self.style().standardIcon(
                self.style().StandardPixmap.SP_ComputerIcon
            ))
            self.tray.setToolTip("Screen Translator - Overlay Mode")

            menu = QMenu()

            show_action = QAction("Show Control Panel", self)
            show_action.triggered.connect(self.show)
            menu.addAction(show_action)

            menu.addSeparator()

            translate_action = QAction("Translate Screen", self)
            translate_action.triggered.connect(self._translate_screen)
            menu.addAction(translate_action)

            region_action = QAction("Translate Region", self)
            region_action.triggered.connect(self._select_region)
            menu.addAction(region_action)

            menu.addSeparator()

            quit_action = QAction("Quit", self)
            quit_action.triggered.connect(self._quit_app)
            menu.addAction(quit_action)

            self.tray.setContextMenu(menu)
            self.tray.activated.connect(self._on_tray_activated)
            self.tray.show()
            logger.info("System tray initialized")
        except Exception as e:
            logger.error(f"Failed to setup tray: {e}")

    def _on_tray_activated(self, reason):
        """Handle tray icon activation."""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show()
            self.activateWindow()

    def _on_direction_changed(self, index):
        """Handle direction change."""
        self.current_direction = self.direction_combo.currentData()
        if self.overlay:
            self.overlay.set_direction(self.current_direction)
        logger.info(f"Direction changed to: {self.current_direction}")

    def _on_toggle_original(self, checked):
        """Toggle showing original text regions."""
        if self.overlay:
            self.overlay.show_original = checked
            self.overlay.update()

    def _translate_screen(self):
        """Translate full screen."""
        logger.info("=== TRANSLATE SCREEN REQUESTED ===")
        self._update_status("Starting translation...")

        if not self.overlay:
            self._update_status("ERROR: Overlay not initialized!")
            logger.error("Overlay not initialized")
            return

        self._set_ui_busy(True)

        # Hide control panel during capture
        was_visible = self.isVisible()
        if was_visible:
            self.hide()

        logger.info("Waiting before capture...")
        QTimer.singleShot(200, lambda: self._do_translate(None, was_visible))

    def _do_translate(self, region: Optional[tuple], restore_panel: bool):
        """Perform translation."""
        logger.info(f"Starting translation, region={region}")

        try:
            self.overlay.refresh(region)
        except Exception as e:
            logger.error(f"Translation error: {e}")
            self._update_status(f"Error: {e}")

        if restore_panel:
            QTimer.singleShot(500, self.show)

        self._set_ui_busy(False)

    def _select_region(self):
        """Start region selection."""
        logger.info("=== SELECT REGION REQUESTED ===")

        if not self.region_selector:
            self._update_status("ERROR: Region selector not initialized!")
            return

        self._update_status("Select a region...")
        self.hide()
        if self.overlay:
            self.overlay.hide()
        QTimer.singleShot(100, self.region_selector.show)

    def _on_region_selected(self, x: int, y: int, w: int, h: int):
        """Handle region selection."""
        logger.info(f"Region selected: x={x}, y={y}, w={w}, h={h}")
        self.show()
        self._update_status("Translating region...")
        self._set_ui_busy(True)

        QTimer.singleShot(100, lambda: self._do_translate((x, y, w, h), True))

    def _on_selection_cancelled(self):
        """Handle region selection cancelled."""
        logger.info("Region selection cancelled")
        self.show()
        self._update_status("Selection cancelled")

    def _toggle_overlay(self):
        """Toggle overlay visibility."""
        if self.overlay:
            self.overlay.toggle()

    def _clear_overlay(self):
        """Clear overlay."""
        if self.overlay:
            self.overlay.clear()

    def _toggle_direction(self):
        """Toggle translation direction."""
        current_index = self.direction_combo.currentIndex()
        new_index = 1 - current_index
        self.direction_combo.setCurrentIndex(new_index)
        logger.info(f"Direction toggled to: {self.direction_combo.currentText()}")

        if self.tray:
            self.tray.showMessage(
                "Direction Changed",
                f"Now: {self.direction_combo.currentText()}",
                QSystemTrayIcon.MessageIcon.Information,
                1500
            )

    def _update_status(self, status: str):
        """Update status label."""
        logger.info(f"Status: {status}")
        self.status_label.setText(status)

    def _set_ui_busy(self, busy: bool):
        """Enable/disable UI during operations."""
        self.translate_btn.setEnabled(not busy)
        self.region_btn.setEnabled(not busy)
        self.direction_combo.setEnabled(not busy)

    def _quit_app(self):
        """Quit the application."""
        logger.info("Quitting application...")
        if self.hotkey_manager:
            self.hotkey_manager.stop()
        if self.overlay:
            self.overlay.clear()
        QApplication.quit()

    def closeEvent(self, event):
        """Minimize to tray instead of closing."""
        event.ignore()
        self.hide()
        if self.tray:
            self.tray.showMessage(
                "Screen Translator",
                "Running in background. Use hotkeys or tray icon.",
                QSystemTrayIcon.MessageIcon.Information,
                2000
            )


def main():
    """Main entry point for overlay mode."""
    print("=" * 60)
    print("     Screen Translator (Overlay Mode)")
    print("=" * 60)
    print()
    print("Hotkeys:")
    print(f"  {Config.HOTKEY_TRANSLATE_SCREEN} - Translate full screen")
    print(f"  {Config.HOTKEY_TRANSLATE_REGION} - Select region to translate")
    print(f"  {Config.HOTKEY_TOGGLE_DIRECTION} - Toggle direction (EN<->JA)")
    print(f"  {Config.HOTKEY_QUIT} - Quit application")
    print()
    print("=" * 60)
    print()
    print("NOTE: If hotkeys don't work, use the buttons in the control panel.")
    print("      On macOS, grant Accessibility permissions to Terminal/Python.")
    print("      On Windows, try running as Administrator.")
    print()
    print("Loading... (check terminal for debug logs)")
    print()

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    controller = OverlayController()
    controller.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
