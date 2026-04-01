"""Region selection overlay for selecting screen areas."""

from PyQt6.QtCore import Qt, QPoint, QRect, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QPen, QCursor
from PyQt6.QtWidgets import QWidget, QApplication


class RegionSelector(QWidget):
    """
    Full-screen overlay for selecting a region with mouse.

    Signals:
        region_selected: Emitted when a region is selected (x, y, width, height)
        selection_cancelled: Emitted when selection is cancelled (Escape key)
    """

    region_selected = pyqtSignal(int, int, int, int)
    selection_cancelled = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.start_point = QPoint()
        self.end_point = QPoint()
        self.is_selecting = False

        self._setup_ui()

    def _setup_ui(self):
        """Configure the overlay window."""
        # Frameless, fullscreen, always on top
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(QCursor(Qt.CursorShape.CrossCursor))

        # Cover all screens
        screen = QApplication.primaryScreen()
        geometry = screen.geometry()

        # Get combined geometry of all screens
        for s in QApplication.screens():
            geometry = geometry.united(s.geometry())

        self.setGeometry(geometry)

    def showEvent(self, event):
        """Reset state when shown."""
        self.start_point = QPoint()
        self.end_point = QPoint()
        self.is_selecting = False
        super().showEvent(event)

    def paintEvent(self, event):
        """Draw the selection overlay."""
        painter = QPainter(self)

        # Semi-transparent dark overlay
        painter.fillRect(self.rect(), QColor(0, 0, 0, 100))

        if self.is_selecting and not self.start_point.isNull():
            # Calculate selection rectangle
            rect = QRect(self.start_point, self.end_point).normalized()

            # Clear the selected area (make it transparent)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            painter.fillRect(rect, Qt.GlobalColor.transparent)

            # Draw border around selection
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            pen = QPen(QColor(0, 120, 215), 2)
            painter.setPen(pen)
            painter.drawRect(rect)

            # Draw size label
            size_text = f"{rect.width()} x {rect.height()}"
            painter.setPen(QColor(255, 255, 255))
            painter.drawText(rect.bottomRight() + QPoint(-80, 20), size_text)

        # Draw instructions
        painter.setPen(QColor(255, 255, 255))
        painter.drawText(20, 30, "Click and drag to select region. Press ESC to cancel.")

    def mousePressEvent(self, event):
        """Start selection on mouse press."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.start_point = event.pos()
            self.end_point = event.pos()
            self.is_selecting = True
            self.update()

    def mouseMoveEvent(self, event):
        """Update selection during drag."""
        if self.is_selecting:
            self.end_point = event.pos()
            self.update()

    def mouseReleaseEvent(self, event):
        """Complete selection on mouse release."""
        if event.button() == Qt.MouseButton.LeftButton and self.is_selecting:
            self.is_selecting = False
            self.end_point = event.pos()

            # Calculate final rectangle
            rect = QRect(self.start_point, self.end_point).normalized()

            # Only emit if region has meaningful size
            if rect.width() > 10 and rect.height() > 10:
                self.hide()
                self.region_selected.emit(
                    rect.x(),
                    rect.y(),
                    rect.width(),
                    rect.height()
                )
            else:
                self.update()

    def keyPressEvent(self, event):
        """Handle keyboard events."""
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            self.selection_cancelled.emit()
        else:
            super().keyPressEvent(event)
