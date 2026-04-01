"""OCR service for detecting text with bounding boxes."""

import os
import sys
import time
import logging
from dataclasses import dataclass
from typing import List, Tuple
from pathlib import Path

import easyocr
from PIL import Image, ImageEnhance, ImageFilter
import numpy as np

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


@dataclass
class TextRegion:
    """A detected text region with bounding box."""
    text: str
    bbox: Tuple[int, int, int, int]  # (x, y, width, height)
    confidence: float
    translated: str = ""


def check_network_connectivity():
    """Check if we can reach the internet for model downloads."""
    import socket

    hosts_to_check = [
        ("github.com", 443),
        ("huggingface.co", 443),
        ("www.googleapis.com", 443),
    ]

    logger.info("Checking network connectivity...")

    for host, port in hosts_to_check:
        try:
            socket.setdefaulttimeout(5)
            socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((host, port))
            logger.info(f"  ✓ {host}:{port} - reachable")
        except socket.error as e:
            logger.warning(f"  ✗ {host}:{port} - UNREACHABLE ({e})")
            return False

    return True


def get_easyocr_model_path():
    """Get the EasyOCR model directory path."""
    # EasyOCR stores models in ~/.EasyOCR by default
    home = Path.home()
    model_dir = home / ".EasyOCR" / "model"
    return model_dir


def check_existing_models(languages: List[str]):
    """Check which models are already downloaded."""
    model_dir = get_easyocr_model_path()

    logger.info(f"Model directory: {model_dir}")

    if not model_dir.exists():
        logger.info("Model directory does not exist - will be created on first download")
        return False

    # Check for expected model files
    existing_files = list(model_dir.glob("*.pth"))
    logger.info(f"Existing model files: {len(existing_files)}")
    for f in existing_files:
        size_mb = f.stat().st_size / (1024 * 1024)
        logger.info(f"  - {f.name} ({size_mb:.1f} MB)")

    return len(existing_files) > 0


class DownloadProgressHandler:
    """Handler to track download progress."""

    def __init__(self):
        self.last_update = time.time()
        self.started = False

    def __call__(self, block_num, block_size, total_size):
        if not self.started:
            logger.info(f"Download started - Total size: {total_size / (1024*1024):.1f} MB")
            self.started = True

        downloaded = block_num * block_size
        if total_size > 0:
            percent = (downloaded / total_size) * 100
            downloaded_mb = downloaded / (1024 * 1024)
            total_mb = total_size / (1024 * 1024)

            # Update every 2 seconds
            now = time.time()
            if now - self.last_update >= 2:
                logger.info(f"Downloading: {downloaded_mb:.1f}/{total_mb:.1f} MB ({percent:.1f}%)")
                self.last_update = now


class OCRService:
    """Service for detecting text regions in images."""

    def __init__(self, languages: List[str] = None, verbose: bool = True):
        """
        Initialize OCR service.

        Args:
            languages: List of language codes (e.g., ['en', 'ja'])
            verbose: Enable verbose logging
        """
        if languages is None:
            languages = ['en', 'ja']

        self.verbose = verbose

        logger.info("=" * 50)
        logger.info("Initializing EasyOCR Service")
        logger.info(f"Languages: {languages}")
        logger.info("=" * 50)

        # Check existing models
        has_models = check_existing_models(languages)

        if not has_models:
            logger.info("")
            logger.info("First-time setup: Models need to be downloaded")
            logger.info("This may take several minutes depending on your network speed")
            logger.info("")

            # Check network
            if not check_network_connectivity():
                logger.error("")
                logger.error("NETWORK ISSUE DETECTED!")
                logger.error("Cannot reach model download servers.")
                logger.error("Please check:")
                logger.error("  1. Internet connection")
                logger.error("  2. Proxy settings (HTTP_PROXY, HTTPS_PROXY)")
                logger.error("  3. Firewall rules")
                logger.error("")
                raise ConnectionError("Cannot reach model download servers")

        # Load EasyOCR with timing
        logger.info("")
        logger.info("Loading EasyOCR reader...")
        start_time = time.time()

        try:
            # Patch urllib to show progress (for model downloads)
            import urllib.request
            original_urlretrieve = urllib.request.urlretrieve

            def urlretrieve_with_progress(url, filename=None, reporthook=None, data=None):
                logger.info(f"Downloading from: {url[:80]}...")
                progress = DownloadProgressHandler()
                return original_urlretrieve(url, filename, progress, data)

            urllib.request.urlretrieve = urlretrieve_with_progress

            self.reader = easyocr.Reader(
                languages,
                gpu=False,
                verbose=verbose
            )

            # Restore original
            urllib.request.urlretrieve = original_urlretrieve

        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(f"Failed to load EasyOCR after {elapsed:.1f}s")
            logger.error(f"Error: {e}")
            logger.error("")
            logger.error("Troubleshooting:")
            logger.error("  1. Check network connectivity")
            logger.error("  2. Try setting: export HTTPS_PROXY=your_proxy")
            logger.error("  3. Manually download models to ~/.EasyOCR/model/")
            raise

        elapsed = time.time() - start_time
        logger.info(f"EasyOCR loaded successfully in {elapsed:.1f}s")
        logger.info("=" * 50)

    def _preprocess(self, image: Image.Image) -> Image.Image:
        """Preprocess image for better OCR accuracy."""
        image = ImageEnhance.Contrast(image).enhance(1.5)
        image = image.filter(ImageFilter.SHARPEN)
        return image

    def detect_text(self, image: Image.Image, min_confidence: float = 0.5) -> List[TextRegion]:
        """
        Detect text regions in an image.

        Args:
            image: PIL Image to analyze
            min_confidence: Minimum confidence threshold

        Returns:
            List of TextRegion objects with bounding boxes
        """
        # Preprocess for better accuracy
        image = self._preprocess(image)

        # Convert PIL Image to numpy array
        img_array = np.array(image)

        # Run OCR
        results = self.reader.readtext(img_array)

        regions = []
        for (bbox, text, confidence) in results:
            if confidence < min_confidence:
                continue

            # Convert bbox from [[x1,y1], [x2,y1], [x2,y2], [x1,y2]] to (x, y, w, h)
            x_coords = [point[0] for point in bbox]
            y_coords = [point[1] for point in bbox]

            x = int(min(x_coords))
            y = int(min(y_coords))
            w = int(max(x_coords) - x)
            h = int(max(y_coords) - y)

            regions.append(TextRegion(
                text=text,
                bbox=(x, y, w, h),
                confidence=confidence
            ))

        return regions

    def detect_and_group(
        self,
        image: Image.Image,
        min_confidence: float = 0.5,
        line_threshold: int = 20
    ) -> List[TextRegion]:
        """
        Detect text and group nearby regions into lines.

        Args:
            image: PIL Image to analyze
            min_confidence: Minimum confidence threshold
            line_threshold: Vertical distance to consider same line

        Returns:
            List of grouped TextRegion objects
        """
        regions = self.detect_text(image, min_confidence)

        if not regions:
            return []

        # Sort by y position, then x
        regions.sort(key=lambda r: (r.bbox[1], r.bbox[0]))

        # Group into lines
        lines = []
        current_line = [regions[0]]
        current_y = regions[0].bbox[1]

        for region in regions[1:]:
            if abs(region.bbox[1] - current_y) <= line_threshold:
                current_line.append(region)
            else:
                lines.append(current_line)
                current_line = [region]
                current_y = region.bbox[1]

        if current_line:
            lines.append(current_line)

        # Merge each line into single region
        merged_regions = []
        for line in lines:
            line.sort(key=lambda r: r.bbox[0])  # Sort by x

            # Combine text
            combined_text = " ".join(r.text for r in line)

            # Calculate bounding box for entire line
            x = min(r.bbox[0] for r in line)
            y = min(r.bbox[1] for r in line)
            x2 = max(r.bbox[0] + r.bbox[2] for r in line)
            y2 = max(r.bbox[1] + r.bbox[3] for r in line)

            avg_confidence = sum(r.confidence for r in line) / len(line)

            merged_regions.append(TextRegion(
                text=combined_text,
                bbox=(x, y, x2 - x, y2 - y),
                confidence=avg_confidence
            ))

        return merged_regions
