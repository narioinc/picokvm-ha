"""Exceptions for the Luckfox PicoKVM client and integration."""

from __future__ import annotations

from typing import Any


class PicoKVMError(Exception):
    """Base exception for all PicoKVM client errors."""


class PicoKVMConnectionError(PicoKVMError):
    """Raised when the PicoKVM cannot be reached or returns an invalid HTTP response."""


class PicoKVMAuthError(PicoKVMError):
    """Raised when authentication fails (HTTP 401) on login or RPC."""


class PicoKVMRpcError(PicoKVMError):
    """Raised when the PicoKVM returns a JSON-RPC 2.0 error payload."""

    def __init__(self, code: int, message: str, data: Any | None = None) -> None:
        super().__init__(f"JSON-RPC error {code}: {message}")
        self.code = code
        self.rpc_message = message
        self.data = data
