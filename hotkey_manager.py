"""Global hotkey management using pynput."""

from typing import Callable, Dict, Set
from threading import Thread

from pynput import keyboard


class HotkeyManager:
    """
    Manages global hotkeys using pynput.

    Hotkeys are specified as strings like "ctrl+shift+t".
    """

    def __init__(self):
        self.hotkeys: Dict[frozenset, Callable] = {}
        self.current_keys: Set[keyboard.Key | keyboard.KeyCode] = set()
        self.listener: keyboard.Listener | None = None
        self._running = False

    def _parse_hotkey(self, hotkey_str: str) -> frozenset:
        """Parse a hotkey string into a frozenset of keys."""
        keys = set()
        parts = hotkey_str.lower().split("+")

        key_map = {
            "ctrl": keyboard.Key.ctrl_l,
            "control": keyboard.Key.ctrl_l,
            "shift": keyboard.Key.shift_l,
            "alt": keyboard.Key.alt_l,
            "cmd": keyboard.Key.cmd,
            "super": keyboard.Key.cmd,
        }

        for part in parts:
            part = part.strip()
            if part in key_map:
                keys.add(key_map[part])
            elif len(part) == 1:
                keys.add(keyboard.KeyCode.from_char(part))
            else:
                # Try to find in Key enum
                try:
                    keys.add(getattr(keyboard.Key, part))
                except AttributeError:
                    print(f"Unknown key: {part}")

        return frozenset(keys)

    def register(self, hotkey_str: str, callback: Callable):
        """
        Register a hotkey with a callback.

        Args:
            hotkey_str: Hotkey string (e.g., "ctrl+shift+t")
            callback: Function to call when hotkey is pressed
        """
        key_combo = self._parse_hotkey(hotkey_str)
        self.hotkeys[key_combo] = callback

    def unregister(self, hotkey_str: str):
        """Unregister a hotkey."""
        key_combo = self._parse_hotkey(hotkey_str)
        self.hotkeys.pop(key_combo, None)

    def _normalize_key(self, key) -> keyboard.Key | keyboard.KeyCode:
        """Normalize key to handle left/right variants."""
        # Map right-side modifiers to left-side for matching
        if key == keyboard.Key.ctrl_r:
            return keyboard.Key.ctrl_l
        if key == keyboard.Key.shift_r:
            return keyboard.Key.shift_l
        if key == keyboard.Key.alt_r:
            return keyboard.Key.alt_l
        return key

    def _on_press(self, key):
        """Handle key press events."""
        normalized = self._normalize_key(key)
        self.current_keys.add(normalized)

        # Check if any registered hotkey matches
        current_frozen = frozenset(self.current_keys)
        for hotkey, callback in self.hotkeys.items():
            if hotkey <= current_frozen:  # hotkey is subset of current keys
                # Run callback in separate thread to avoid blocking
                Thread(target=callback, daemon=True).start()
                # Clear keys to prevent repeated triggers
                self.current_keys.clear()
                break

    def _on_release(self, key):
        """Handle key release events."""
        normalized = self._normalize_key(key)
        self.current_keys.discard(normalized)

    def start(self):
        """Start listening for hotkeys."""
        if self._running:
            return

        self._running = True
        self.listener = keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release
        )
        self.listener.start()

    def stop(self):
        """Stop listening for hotkeys."""
        self._running = False
        if self.listener:
            self.listener.stop()
            self.listener = None
        self.current_keys.clear()
