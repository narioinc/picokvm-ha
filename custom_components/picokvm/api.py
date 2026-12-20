"""Async JSON-RPC 2.0 client for the Luckfox PicoKVM HTTP API.

Implemented natively on ``aiohttp`` with session-cookie authentication
(``POST /auth/login-local``) and JSON-RPC 2.0 calls (``POST /api/rpc``).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Literal

import aiohttp

from .const import (
    DEFAULT_POWER_LONG_PRESS_DURATION,
    DEFAULT_TIMEOUT,
    LOGIN_PATH,
    RPC_PATH,
)
from .exceptions import (
    PicoKVMAuthError,
    PicoKVMConnectionError,
    PicoKVMRpcError,
)
from .hid import (
    ASCII_TO_HID,
    KEYNAME_TO_KEYCODE,
    MODIFIER_BITS,
    MOUSE_BUTTON_BITS,
)
from .models import KeyboardLedState, UsbState, VideoState

_LOGGER = logging.getLogger(__name__)

VirtualMediaMode = Literal["cdrom", "disk"]
_VIRTUAL_MEDIA_MODE_MAP: dict[str, str] = {"cdrom": "CDROM", "disk": "Disk"}


def normalize_base_url(url: str) -> str:
    """Normalize a user-supplied PicoKVM URL to scheme + host[:port] with no trailing slash."""
    cleaned = url.strip().rstrip("/")
    if not cleaned:
        raise ValueError("PicoKVM URL must not be empty")
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"http://{cleaned}"
    return cleaned


class PicoKVMClient:
    """Async JSON-RPC 2.0 client for a Luckfox PicoKVM device."""

    def __init__(
        self,
        base_url: str,
        *,
        password: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        verify_ssl: bool = False,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        self._base_url = normalize_base_url(base_url)
        self._password = password if password else None
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._verify_ssl = verify_ssl
        self._owns_session = session is None
        self._session = session
        self._request_id = 0
        self._auth_lock = asyncio.Lock()

    @property
    def base_url(self) -> str:
        """Return the normalized base URL."""
        return self._base_url

    def _get_session(self) -> aiohttp.ClientSession:
        """Return or lazily create a dedicated aiohttp session with IP-safe cookie jar."""
        if self._session is None or self._session.closed:
            # unsafe=True is required so aiohttp stores cookies for raw IPv4/IPv6 hosts.
            connector = aiohttp.TCPConnector(ssl=self._verify_ssl)
            self._session = aiohttp.ClientSession(
                cookie_jar=aiohttp.CookieJar(unsafe=True),
                connector=connector,
                timeout=self._timeout,
            )
            self._owns_session = True
        return self._session

    async def async_close(self) -> None:
        """Close the underlying aiohttp session if owned by this client."""
        if self._owns_session and self._session is not None and not self._session.closed:
            await self._session.close()

    async def __aenter__(self) -> PicoKVMClient:
        if self._password is not None:
            await self.async_login()
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.async_close()

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------
    async def async_login(self, password: str | None = None) -> None:
        """Authenticate via ``POST /auth/login-local`` and store the session cookie."""
        pwd = password if password is not None else self._password
        if not pwd:
            return

        session = self._get_session()
        url = f"{self._base_url}{LOGIN_PATH}"
        try:
            async with session.post(url, json={"password": pwd}, timeout=self._timeout) as resp:
                if resp.status == 401:
                    raise PicoKVMAuthError("Login rejected: invalid password")
                if resp.status >= 400:
                    body = (await resp.text())[:200]
                    raise PicoKVMConnectionError(
                        f"Login failed with HTTP {resp.status}: {body}"
                    )
        except (aiohttp.ClientError, TimeoutError) as err:
            raise PicoKVMConnectionError(f"Login request failed: {err}") from err

    # ------------------------------------------------------------------
    # JSON-RPC 2.0 transport
    # ------------------------------------------------------------------
    async def async_rpc(
        self,
        method: str,
        *,
        _allow_reauth: bool = True,
        **params: Any,
    ) -> Any:
        """Send a JSON-RPC 2.0 request to ``POST /api/rpc`` and return ``result``."""
        self._request_id += 1
        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": self._request_id,
            "method": method,
        }
        if params:
            payload["params"] = params

        session = self._get_session()
        url = f"{self._base_url}{RPC_PATH}"
        try:
            async with session.post(url, json=payload, timeout=self._timeout) as resp:
                if resp.status == 401:
                    if _allow_reauth and self._password is not None:
                        _LOGGER.debug(
                            "Session expired for %s on RPC %s; re-authenticating",
                            self._base_url,
                            method,
                        )
                        async with self._auth_lock:
                            await self.async_login()
                        return await self.async_rpc(
                            method, _allow_reauth=False, **params
                        )
                    raise PicoKVMAuthError(f"RPC {method!r} rejected: not authenticated")

                if resp.status >= 400:
                    body = (await resp.text())[:200]
                    raise PicoKVMConnectionError(
                        f"RPC {method!r} failed with HTTP {resp.status}: {body}"
                    )

                try:
                    envelope = await resp.json(content_type=None)
                except (ValueError, aiohttp.ContentTypeError) as err:
                    raise PicoKVMConnectionError(
                        f"RPC {method!r} returned invalid JSON: {err}"
                    ) from err
        except (aiohttp.ClientError, TimeoutError) as err:
            raise PicoKVMConnectionError(f"RPC {method!r} request failed: {err}") from err

        if not isinstance(envelope, dict):
            raise PicoKVMConnectionError(
                f"RPC {method!r} returned non-object JSON payload: {type(envelope).__name__}"
            )

        if "error" in envelope and envelope["error"] is not None:
            err_obj = envelope["error"]
            if isinstance(err_obj, dict):
                code = int(err_obj.get("code", -32000))
                message = str(err_obj.get("message", "Unknown JSON-RPC error"))
                data = err_obj.get("data")
                raise PicoKVMRpcError(code, message, data)
            raise PicoKVMRpcError(-32000, str(err_obj))

        return envelope.get("result")

    # ------------------------------------------------------------------
    # Device & telemetry methods
    # ------------------------------------------------------------------
    async def async_ping(self) -> bool:
        """Return True if the PicoKVM responds to ``ping`` with ``"pong"``."""
        try:
            result = await self.async_rpc("ping")
        except PicoKVMRpcError:
            return False
        return bool(result == "pong")

    async def async_get_device_id(self) -> str:
        """Return the PicoKVM device ID string."""
        result = await self.async_rpc("getDeviceID")
        if not isinstance(result, str) or not result:
            raise PicoKVMConnectionError(
                f"getDeviceID returned unexpected value: {result!r}"
            )
        return result

    async def async_get_video_state(self) -> VideoState:
        """Return the current HDMI video input state."""
        result = await self.async_rpc("getVideoState")
        if not isinstance(result, dict):
            raise PicoKVMConnectionError(
                f"getVideoState returned unexpected value: {result!r}"
            )
        return VideoState.from_dict(result)

    async def async_get_usb_state(self) -> UsbState:
        """Return the current USB gadget state."""
        result = await self.async_rpc("getUSBState")
        return UsbState(state=str(result))

    async def async_get_keyboard_led_state(self) -> KeyboardLedState:
        """Return the host keyboard LED state."""
        result = await self.async_rpc("getKeyboardLedState")
        if not isinstance(result, dict):
            raise PicoKVMConnectionError(
                f"getKeyboardLedState returned unexpected value: {result!r}"
            )
        return KeyboardLedState.from_dict(result)

    # ------------------------------------------------------------------
    # Power & device management
    # ------------------------------------------------------------------
    async def async_trigger_power(self) -> None:
        """Trigger a short press of the ATX power button."""
        await self.async_rpc("triggerPower")

    async def async_set_io_status(
        self, io_name: Literal["power", "reset"], status: bool
    ) -> None:
        """Set the raw ATX IO output line (``power`` or ``reset``) high or low."""
        if io_name not in ("power", "reset"):
            raise ValueError(f"Unsupported IO line: {io_name!r}")
        await self.async_rpc("setIOStatus", ioName=io_name, status=status)

    async def async_trigger_power_long(
        self, duration: float = DEFAULT_POWER_LONG_PRESS_DURATION
    ) -> None:
        """Hold the ATX power button high for ``duration`` seconds, then release."""
        if duration <= 0:
            raise ValueError(f"duration must be > 0 (got {duration})")
        await self.async_set_io_status("power", True)
        try:
            await asyncio.sleep(duration)
        finally:
            await self.async_set_io_status("power", False)

    async def async_trigger_reset(self) -> None:
        """Trigger a short press of the ATX reset button."""
        await self.async_rpc("triggerReset")

    async def async_reboot(self, *, force: bool = False) -> None:
        """Reboot the PicoKVM device itself."""
        await self.async_rpc("reboot", force=force)

    async def async_send_usb_wakeup_signal(self) -> None:
        """Send a USB remote-wakeup signal to the attached host."""
        await self.async_rpc("sendUsbWakeupSignal")

    async def async_send_wol_magic_packet(self, mac_address: str) -> None:
        """Send a Wake-on-LAN magic packet from the PicoKVM's LAN interface."""
        await self.async_rpc("sendWOLMagicPacket", macAddress=mac_address)

    # ------------------------------------------------------------------
    # Virtual media
    # ------------------------------------------------------------------
    async def async_mount_with_http(
        self,
        url: str,
        mode: VirtualMediaMode = "cdrom",
    ) -> None:
        """Mount a remote ISO/disk image over HTTP."""
        firmware_mode = _VIRTUAL_MEDIA_MODE_MAP.get(mode.lower())
        if firmware_mode is None:
            raise ValueError(f"Unsupported virtual media mode: {mode!r}")
        await self.async_rpc("mountWithHTTP", url=url, mode=firmware_mode)

    async def async_mount_built_in_image(self, filename: str) -> None:
        """Mount a built-in helper image from firmware."""
        await self.async_rpc("mountBuiltInImage", filename=filename)

    async def async_mount_with_storage(
        self,
        filename: str,
        mode: VirtualMediaMode = "cdrom",
    ) -> None:
        """Mount an image stored on the PicoKVM's local storage."""
        firmware_mode = _VIRTUAL_MEDIA_MODE_MAP.get(mode.lower())
        if firmware_mode is None:
            raise ValueError(f"Unsupported virtual media mode: {mode!r}")
        await self.async_rpc("mountWithStorage", filename=filename, mode=firmware_mode)

    async def async_unmount_image(self) -> None:
        """Unmount any currently mounted virtual media."""
        await self.async_rpc("unmountImage")

    # ------------------------------------------------------------------
    # Low-level USB HID reports
    # ------------------------------------------------------------------
    async def async_keyboard_report(self, modifier: int, keys: list[int]) -> None:
        """Send a raw USB HID keyboard Boot-Protocol report."""
        await self.async_rpc("keyboardReport", modifier=modifier, keys=keys)

    async def async_abs_mouse_report(
        self, x: int, y: int, buttons: int = 0
    ) -> None:
        """Send an absolute-pointer USB HID mouse report (0..32767)."""
        await self.async_rpc("absMouseReport", x=x, y=y, buttons=buttons)

    async def async_rel_mouse_report(
        self, dx: int, dy: int, buttons: int = 0
    ) -> None:
        """Send a relative-motion USB HID mouse report (-128..127)."""
        await self.async_rpc("relMouseReport", dx=dx, dy=dy, buttons=buttons)

    async def async_wheel_report(self, wheel_y: int) -> None:
        """Send a mouse-wheel HID report (-128..127; positive = up)."""
        await self.async_rpc("wheelReport", wheelY=wheel_y)

    # ------------------------------------------------------------------
    # High-level USB HID helpers
    # ------------------------------------------------------------------
    async def async_type_text(self, text: str, *, delay_ms: float = 5.0) -> None:
        """Type a US-ASCII string into the attached host."""
        # Validate all characters before sending any keystrokes.
        sequence: list[tuple[int, int]] = []
        for ch in text:
            mapped = ASCII_TO_HID.get(ch)
            if mapped is None:
                raise ValueError(
                    f"Character {ch!r} is not in the printable US-ASCII range"
                )
            keycode, requires_shift = mapped
            modifier = MODIFIER_BITS["shift"] if requires_shift else 0
            sequence.append((modifier, keycode))

        delay_s = max(delay_ms, 0.0) / 1000.0
        for modifier, keycode in sequence:
            await self.async_keyboard_report(modifier, [keycode])
            await self.async_keyboard_report(0, [])
            if delay_s > 0:
                await asyncio.sleep(delay_s)

    async def async_key_press(self, key: str) -> None:
        """Press and release a single named key (e.g. ``"Enter"``, ``"F2"``)."""
        keycode = KEYNAME_TO_KEYCODE.get(key.strip().lower())
        if keycode is None:
            raise ValueError(f"Unknown key name: {key!r}")
        await self.async_keyboard_report(0, [keycode])
        await self.async_keyboard_report(0, [])

    async def async_key_combo(self, combo: str) -> None:
        """Press and release a key combination (e.g. ``"Ctrl+Alt+Del"``)."""
        tokens = [t.strip().lower() for t in combo.split("+") if t.strip()]
        if not tokens:
            raise ValueError(f"Empty key combo: {combo!r}")

        modifier = 0
        for tok in tokens[:-1]:
            bit = MODIFIER_BITS.get(tok)
            if bit is None:
                raise ValueError(f"Unknown modifier {tok!r} in combo {combo!r}")
            modifier |= bit

        last = tokens[-1]
        keycode = KEYNAME_TO_KEYCODE.get(last)
        if keycode is None:
            raise ValueError(f"Unknown key {last!r} in combo {combo!r}")

        await self.async_keyboard_report(modifier, [keycode])
        await self.async_keyboard_report(0, [])

    async def async_click(
        self, x: int, y: int, *, button: str = "left"
    ) -> None:
        """Click at absolute HID pointer coordinates (0..32767)."""
        button_lc = button.strip().lower()
        mask = MOUSE_BUTTON_BITS.get(button_lc)
        if mask is None:
            raise ValueError(
                f"Unknown mouse button {button!r}; expected one of {sorted(MOUSE_BUTTON_BITS)}"
            )
        await self.async_abs_mouse_report(x, y, 0)
        await self.async_abs_mouse_report(x, y, mask)
        await self.async_abs_mouse_report(x, y, 0)
