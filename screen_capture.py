"""Screen capture utilities."""

from typing import Optional

import mss
import mss.tools
from PIL import Image


class ScreenCapture:
    """
    Utility class for capturing screen content.

    Note: mss uses thread-local storage, so we create a new instance
    for each capture operation to ensure thread safety.
    """

    def __init__(self):
        # Don't store mss instance - create fresh one each time for thread safety
        pass

    @staticmethod
    def _create_mss():
        """Create a new mss instance (thread-safe)."""
        return mss.mss()

    def capture_full_screen(self, monitor_index: int = 1) -> Image.Image:
        """
        Capture the full screen.

        Args:
            monitor_index: Monitor to capture (0=all, 1=primary, 2+=secondary)

        Returns:
            PIL Image of the screen
        """
        with mss.mss() as sct:
            monitor = sct.monitors[monitor_index]
            screenshot = sct.grab(monitor)
            return Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")

    def capture_region(
        self,
        left: int,
        top: int,
        width: int,
        height: int
    ) -> Optional[Image.Image]:
        """
        Capture a specific region of the screen.

        Args:
            left: X coordinate of top-left corner
            top: Y coordinate of top-left corner
            width: Width of region
            height: Height of region

        Returns:
            PIL Image of the region, or None if invalid
        """
        if width <= 0 or height <= 0:
            return None

        region = {
            "left": left,
            "top": top,
            "width": width,
            "height": height
        }

        try:
            with mss.mss() as sct:
                screenshot = sct.grab(region)
                return Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
        except Exception as e:
            print(f"Error capturing region: {e}")
            return None

    def get_screen_size(self, monitor_index: int = 1) -> tuple[int, int]:
        """Get the size of a monitor."""
        with mss.mss() as sct:
            monitor = sct.monitors[monitor_index]
            return monitor["width"], monitor["height"]

    def close(self):
        """Clean up resources (no-op now, kept for compatibility)."""
        pass


# Standalone functions for use in threads
def capture_screen(monitor_index: int = 1) -> Image.Image:
    """Thread-safe full screen capture."""
    with mss.mss() as sct:
        monitor = sct.monitors[monitor_index]
        screenshot = sct.grab(monitor)
        return Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")


def capture_region(left: int, top: int, width: int, height: int) -> Optional[Image.Image]:
    """Thread-safe region capture."""
    if width <= 0 or height <= 0:
        return None

    region = {"left": left, "top": top, "width": width, "height": height}

    try:
        with mss.mss() as sct:
            screenshot = sct.grab(region)
            return Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
    except Exception as e:
        print(f"Error capturing region: {e}")
        return None
