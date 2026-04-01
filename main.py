#!/usr/bin/env python3
"""
Screen Translator - Real-time screen translation between English and Japanese.

Usage:
    python main.py              # Run in overlay mode (default)
    python main.py --panel      # Run in panel mode (input/output)
    python main.py --overlay    # Run in overlay mode

Hotkeys:
    Ctrl+Shift+T - Translate full screen
    Ctrl+Shift+R - Select region to translate
    Ctrl+Shift+D - Toggle translation direction (EN<->JA)
    Ctrl+Shift+Q - Quit application

Modes:
    Overlay Mode: Translations appear directly on screen as semi-transparent boxes
    Panel Mode:   Translations appear in a separate floating panel

Requirements:
    - PyQt6, pynput, mss, Pillow, openai, python-dotenv
    - easyocr (for overlay mode)
"""

import sys
import os

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def print_header():
    """Print application header."""
    print("=" * 55)
    print("        Screen Translator (EN <-> JA)")
    print("=" * 55)
    print("\nHotkeys:")
    print("  Ctrl+Shift+T - Translate full screen")
    print("  Ctrl+Shift+R - Select region to translate")
    print("  Ctrl+Shift+D - Toggle direction (EN<->JA)")
    print("  Ctrl+Shift+Q - Quit application")
    print("=" * 55)


def run_overlay_mode():
    """Run the application in overlay mode."""
    print("\nStarting in OVERLAY MODE...")
    print("Translations will appear directly on screen.\n")
    from app_overlay import main
    main()


def run_panel_mode():
    """Run the application in panel mode."""
    print("\nStarting in PANEL MODE...")
    print("Translations will appear in a floating panel.\n")
    from app import create_app
    app, panel = create_app()
    sys.exit(app.exec())


def main():
    """Main entry point."""
    print_header()

    # Parse command line arguments
    args = sys.argv[1:]

    if "--panel" in args:
        run_panel_mode()
    elif "--overlay" in args or not args:
        run_overlay_mode()
    else:
        print(f"\nUnknown argument: {args[0]}")
        print("\nUsage:")
        print("  python main.py           # Overlay mode (default)")
        print("  python main.py --panel   # Panel mode")
        print("  python main.py --overlay # Overlay mode")
        sys.exit(1)


if __name__ == "__main__":
    main()
