"""Typed data models for Luckfox PicoKVM responses."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class VideoState:
    """HDMI input video state from ``getVideoState``."""

    ready: bool = False
    error: str = ""
    width: int = 0
    height: int = 0
    fps: float = 0.0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VideoState:
        """Create a VideoState from a JSON-RPC result dictionary."""
        return cls(
            ready=bool(data.get("ready", False)),
            error=str(data.get("error", "") or ""),
            width=int(data.get("width", 0) or 0),
            height=int(data.get("height", 0) or 0),
            fps=float(data.get("fps", 0.0) or 0.0),
        )

    @property
    def resolution(self) -> str | None:
        """Return formatted resolution string or None when not ready."""
        if self.width > 0 and self.height > 0:
            return f"{self.width}x{self.height}"
        return None


@dataclass(slots=True)
class UsbState:
    """USB gadget state from ``getUSBState``."""

    state: str = "unknown"


@dataclass(slots=True)
class KeyboardLedState:
    """Host keyboard LED state from ``getKeyboardLedState``."""

    num_lock: bool = False
    caps_lock: bool = False
    scroll_lock: bool = False
    compose: bool = False
    kana: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> KeyboardLedState:
        """Create a KeyboardLedState from a JSON-RPC result dictionary."""
        return cls(
            num_lock=bool(data.get("num_lock", False)),
            caps_lock=bool(data.get("caps_lock", False)),
            scroll_lock=bool(data.get("scroll_lock", False)),
            compose=bool(data.get("compose", False)),
            kana=bool(data.get("kana", False)),
        )


@dataclass(slots=True)
class PicoKVMData:
    """Aggregated state polled by the coordinator."""

    device_id: str
    video: VideoState = field(default_factory=VideoState)
    usb: UsbState | None = None
    keyboard_leds: KeyboardLedState | None = None
