"""USB HID Boot-Protocol lookup tables for Luckfox PicoKVM keyboard and mouse input.

Follows USB HID Usage Tables 1.22, section 10 (Keyboard/Keypad Page 0x07).
"""

from __future__ import annotations

from typing import Final

# USB HID keyboard modifier byte (byte 0 of Boot-Protocol report)
MODIFIER_BITS: Final[dict[str, int]] = {
    "ctrl": 0x01,
    "control": 0x01,
    "shift": 0x02,
    "alt": 0x04,
    "option": 0x04,
    "win": 0x08,
    "meta": 0x08,
    "cmd": 0x08,
    "command": 0x08,
    "gui": 0x08,
    "super": 0x08,
}

# Case-insensitive key names -> USB HID Usage IDs (page 0x07)
KEYNAME_TO_KEYCODE: Final[dict[str, int]] = {
    # Letters
    "a": 0x04,
    "b": 0x05,
    "c": 0x06,
    "d": 0x07,
    "e": 0x08,
    "f": 0x09,
    "g": 0x0A,
    "h": 0x0B,
    "i": 0x0C,
    "j": 0x0D,
    "k": 0x0E,
    "l": 0x0F,
    "m": 0x10,
    "n": 0x11,
    "o": 0x12,
    "p": 0x13,
    "q": 0x14,
    "r": 0x15,
    "s": 0x16,
    "t": 0x17,
    "u": 0x18,
    "v": 0x19,
    "w": 0x1A,
    "x": 0x1B,
    "y": 0x1C,
    "z": 0x1D,
    # Digits
    "1": 0x1E,
    "2": 0x1F,
    "3": 0x20,
    "4": 0x21,
    "5": 0x22,
    "6": 0x23,
    "7": 0x24,
    "8": 0x25,
    "9": 0x26,
    "0": 0x27,
    # Control / whitespace
    "enter": 0x28,
    "return": 0x28,
    "esc": 0x29,
    "escape": 0x29,
    "backspace": 0x2A,
    "tab": 0x2B,
    "space": 0x2C,
    " ": 0x2C,
    # Punctuation
    "-": 0x2D,
    "minus": 0x2D,
    "=": 0x2E,
    "equal": 0x2E,
    "equals": 0x2E,
    "[": 0x2F,
    "leftbracket": 0x2F,
    "]": 0x30,
    "rightbracket": 0x30,
    "\\": 0x31,
    "backslash": 0x31,
    ";": 0x33,
    "semicolon": 0x33,
    "'": 0x34,
    "apostrophe": 0x34,
    "quote": 0x34,
    "`": 0x35,
    "grave": 0x35,
    "backtick": 0x35,
    ",": 0x36,
    "comma": 0x36,
    ".": 0x37,
    "period": 0x37,
    "dot": 0x37,
    "/": 0x38,
    "slash": 0x38,
    "capslock": 0x39,
    "caps": 0x39,
    # Function keys
    "f1": 0x3A,
    "f2": 0x3B,
    "f3": 0x3C,
    "f4": 0x3D,
    "f5": 0x3E,
    "f6": 0x3F,
    "f7": 0x40,
    "f8": 0x41,
    "f9": 0x42,
    "f10": 0x43,
    "f11": 0x44,
    "f12": 0x45,
    # Navigation
    "printscreen": 0x46,
    "prtsc": 0x46,
    "scrolllock": 0x47,
    "pause": 0x48,
    "break": 0x48,
    "insert": 0x49,
    "ins": 0x49,
    "home": 0x4A,
    "pageup": 0x4B,
    "pgup": 0x4B,
    "delete": 0x4C,
    "del": 0x4C,
    "end": 0x4D,
    "pagedown": 0x4E,
    "pgdn": 0x4E,
    # Arrows
    "right": 0x4F,
    "arrowright": 0x4F,
    "left": 0x50,
    "arrowleft": 0x50,
    "down": 0x51,
    "arrowdown": 0x51,
    "up": 0x52,
    "arrowup": 0x52,
    # Application
    "menu": 0x65,
    "app": 0x65,
}


def _build_ascii_to_hid() -> dict[str, tuple[int, bool]]:
    """Build printable US-ASCII -> (usage_id, requires_shift) mapping."""
    table: dict[str, tuple[int, bool]] = {}

    for ch in "abcdefghijklmnopqrstuvwxyz":
        code = KEYNAME_TO_KEYCODE[ch]
        table[ch] = (code, False)
        table[ch.upper()] = (code, True)

    digit_shifted = {
        "1": "!",
        "2": "@",
        "3": "#",
        "4": "$",
        "5": "%",
        "6": "^",
        "7": "&",
        "8": "*",
        "9": "(",
        "0": ")",
    }
    for digit, shifted in digit_shifted.items():
        code = KEYNAME_TO_KEYCODE[digit]
        table[digit] = (code, False)
        table[shifted] = (code, True)

    punctuation = [
        ("-", "_", KEYNAME_TO_KEYCODE["-"]),
        ("=", "+", KEYNAME_TO_KEYCODE["="]),
        ("[", "{", KEYNAME_TO_KEYCODE["["]),
        ("]", "}", KEYNAME_TO_KEYCODE["]"]),
        ("\\", "|", KEYNAME_TO_KEYCODE["\\"]),
        (";", ":", KEYNAME_TO_KEYCODE[";"]),
        ("'", '"', KEYNAME_TO_KEYCODE["'"]),
        ("`", "~", KEYNAME_TO_KEYCODE["`"]),
        (",", "<", KEYNAME_TO_KEYCODE[","]),
        (".", ">", KEYNAME_TO_KEYCODE["."]),
        ("/", "?", KEYNAME_TO_KEYCODE["/"]),
    ]
    for unshifted, shifted, code in punctuation:
        table[unshifted] = (code, False)
        table[shifted] = (code, True)

    table[" "] = (KEYNAME_TO_KEYCODE["space"], False)
    table["\n"] = (KEYNAME_TO_KEYCODE["enter"], False)
    table["\t"] = (KEYNAME_TO_KEYCODE["tab"], False)

    return table


ASCII_TO_HID: Final[dict[str, tuple[int, bool]]] = _build_ascii_to_hid()

MOUSE_BUTTON_BITS: Final[dict[str, int]] = {
    "left": 0x01,
    "right": 0x02,
    "middle": 0x04,
}
