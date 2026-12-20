"""Unit tests for the async Luckfox PicoKVM JSON-RPC 2.0 client."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from aiohttp import web

# Import the pure-Python client modules directly without requiring the full
# ``homeassistant`` package to be installed in the unit-test environment.
_PKG_DIR = Path(__file__).resolve().parents[1] / "custom_components" / "picokvm"


def _load_pkg_modules() -> Any:
    import types

    if "picokvm_testpkg" not in sys.modules:
        pkg = types.ModuleType("picokvm_testpkg")
        pkg.__path__ = [str(_PKG_DIR)]
        sys.modules["picokvm_testpkg"] = pkg

    for mod_name in ("const", "exceptions", "hid", "models", "api"):
        fqname = f"picokvm_testpkg.{mod_name}"
        if fqname not in sys.modules:
            spec = importlib.util.spec_from_file_location(fqname, _PKG_DIR / f"{mod_name}.py")
            assert spec and spec.loader
            mod = importlib.util.module_from_spec(spec)
            sys.modules[fqname] = mod
            spec.loader.exec_module(mod)
    return sys.modules["picokvm_testpkg.api"]


api = _load_pkg_modules()
exceptions = sys.modules["picokvm_testpkg.exceptions"]
hid = sys.modules["picokvm_testpkg.hid"]
models = sys.modules["picokvm_testpkg.models"]

PicoKVMClient = api.PicoKVMClient
normalize_base_url = api.normalize_base_url
PicoKVMAuthError = exceptions.PicoKVMAuthError
PicoKVMConnectionError = exceptions.PicoKVMConnectionError
PicoKVMRpcError = exceptions.PicoKVMRpcError


class MockPicoKVMServer:
    """In-process aiohttp server emulating the Luckfox PicoKVM HTTP/JSON-RPC API."""

    def __init__(self, *, password: str | None = "secret") -> None:
        self.password = password
        self.valid_token = "tok-1"
        self.login_calls: list[dict[str, Any]] = []
        self.rpc_calls: list[dict[str, Any]] = []
        self.rpc_handlers: dict[str, Any] = {
            "ping": lambda params: "pong",
            "getDeviceID": lambda params: "picokvm-deadbeef",
            "getVideoState": lambda params: {
                "ready": True,
                "error": "",
                "width": 1920,
                "height": 1080,
                "fps": 60.0,
            },
            "getUSBState": lambda params: "configured",
            "getKeyboardLedState": lambda params: {
                "num_lock": True,
                "caps_lock": False,
                "scroll_lock": True,
                "compose": False,
                "kana": False,
            },
        }
        self.force_rpc_status: int | None = None
        self.force_raw_body: str | None = None

    def build_app(self) -> web.Application:
        app = web.Application()
        app.router.add_post("/auth/login-local", self._handle_login)
        app.router.add_post("/api/rpc", self._handle_rpc)
        return app

    async def _handle_login(self, request: web.Request) -> web.Response:
        body = await request.json()
        self.login_calls.append(body)
        if self.password is not None and body.get("password") != self.password:
            return web.json_response({"error": "Invalid password"}, status=401)
        resp = web.json_response({"message": "Login successful"}, status=200)
        resp.set_cookie("authToken", self.valid_token, path="/")
        return resp

    async def _handle_rpc(self, request: web.Request) -> web.Response:
        if self.password is not None and request.cookies.get("authToken") != self.valid_token:
            return web.json_response({"error": "Unauthorized"}, status=401)

        if self.force_rpc_status is not None:
            return web.Response(text="forced error", status=self.force_rpc_status)

        if self.force_raw_body is not None:
            return web.Response(text=self.force_raw_body, status=200)

        body = await request.json()
        self.rpc_calls.append(body)
        method = body["method"]
        req_id = body.get("id", 1)
        params = body.get("params") or {}

        if method in self.rpc_handlers:
            handler = self.rpc_handlers[method]
            result = handler(params)
            if isinstance(result, dict) and "__rpc_error__" in result:
                return web.json_response(
                    {"jsonrpc": "2.0", "id": req_id, "error": result["__rpc_error__"]}
                )
            return web.json_response({"jsonrpc": "2.0", "id": req_id, "result": result})

        return web.json_response({"jsonrpc": "2.0", "id": req_id, "result": None})


async def _start_server(
    aiohttp_server: Any, *, password: str | None = "secret"
) -> tuple[MockPicoKVMServer, str]:
    mock = MockPicoKVMServer(password=password)
    server = await aiohttp_server(mock.build_app())
    base_url = f"http://{server.host}:{server.port}"
    return mock, base_url


def test_normalize_base_url() -> None:
    assert normalize_base_url("192.168.1.50") == "http://192.168.1.50"
    assert normalize_base_url("http://192.168.1.50/") == "http://192.168.1.50"
    assert normalize_base_url(" https://kvm.local:8443/ ") == "https://kvm.local:8443"
    with pytest.raises(ValueError):
        normalize_base_url("   ")


async def test_login_cookie_and_typed_queries(aiohttp_server: Any) -> None:
    mock, base_url = await _start_server(aiohttp_server, password="hunter2")

    async with PicoKVMClient(base_url, password="hunter2") as client:
        assert await client.async_ping() is True
        assert await client.async_get_device_id() == "picokvm-deadbeef"

        video = await client.async_get_video_state()
        assert video.ready is True
        assert video.resolution == "1920x1080"
        assert video.fps == pytest.approx(60.0)

        usb = await client.async_get_usb_state()
        assert usb.state == "configured"

        leds = await client.async_get_keyboard_led_state()
        assert leds.num_lock is True
        assert leds.caps_lock is False
        assert leds.scroll_lock is True

    assert len(mock.login_calls) == 1
    assert mock.login_calls[0] == {"password": "hunter2"}
    # Ensure parameterless calls omit "params" key per JSON-RPC 2.0 / PicoKVM convention
    assert all("params" not in call for call in mock.rpc_calls)


async def test_no_password_mode(aiohttp_server: Any) -> None:
    mock, base_url = await _start_server(aiohttp_server, password=None)

    async with PicoKVMClient(base_url, password=None) as client:
        assert await client.async_ping() is True

    assert mock.login_calls == []


async def test_invalid_password_raises_auth_error(aiohttp_server: Any) -> None:
    _, base_url = await _start_server(aiohttp_server, password="correct")

    client = PicoKVMClient(base_url, password="wrong")
    try:
        with pytest.raises(PicoKVMAuthError):
            await client.async_login()
    finally:
        await client.async_close()


async def test_auto_reauth_on_expired_cookie(aiohttp_server: Any) -> None:
    mock, base_url = await _start_server(aiohttp_server, password="hunter2")

    async with PicoKVMClient(base_url, password="hunter2") as client:
        assert await client.async_ping() is True
        # Rotate token server-side to simulate expired session cookie
        mock.valid_token = "tok-2"
        assert await client.async_get_device_id() == "picokvm-deadbeef"

    assert len(mock.login_calls) == 2


async def test_rpc_error_and_http_errors(aiohttp_server: Any) -> None:
    mock, base_url = await _start_server(aiohttp_server, password=None)
    mock.rpc_handlers["unknownMethod"] = lambda _: {
        "__rpc_error__": {"code": -32601, "message": "method not found", "data": {"x": 1}}
    }

    async with PicoKVMClient(base_url) as client:
        with pytest.raises(PicoKVMRpcError) as exc_info:
            await client.async_rpc("unknownMethod")
        assert exc_info.value.code == -32601
        assert exc_info.value.rpc_message == "method not found"
        assert exc_info.value.data == {"x": 1}

        mock.force_rpc_status = 500
        with pytest.raises(PicoKVMConnectionError):
            await client.async_rpc("ping")

        mock.force_rpc_status = None
        mock.force_raw_body = "<html>not json</html>"
        with pytest.raises(PicoKVMConnectionError):
            await client.async_rpc("ping")


async def test_power_media_wol_and_hid_wire_payloads(aiohttp_server: Any) -> None:
    mock, base_url = await _start_server(aiohttp_server, password=None)

    async with PicoKVMClient(base_url) as client:
        await client.async_trigger_power()
        await client.async_trigger_reset()
        await client.async_reboot(force=True)
        await client.async_send_usb_wakeup_signal()
        await client.async_send_wol_magic_packet("aa:bb:cc:dd:ee:ff")
        await client.async_mount_with_http("http://lab/os.iso", mode="cdrom")
        await client.async_mount_with_storage("disk.img", mode="disk")
        await client.async_mount_built_in_image("helper.iso")
        await client.async_unmount_image()
        await client.async_wheel_report(3)
        await client.async_key_combo("Ctrl+Alt+Del")
        await client.async_key_press("F2")
        await client.async_click(1000, 2000, button="right")
        await client.async_type_text("Hi!", delay_ms=0)

    by_method = [(c["method"], c.get("params")) for c in mock.rpc_calls]
    assert ("triggerPower", None) in by_method
    assert ("triggerReset", None) in by_method
    assert ("reboot", {"force": True}) in by_method
    assert ("sendUsbWakeupSignal", None) in by_method
    assert ("sendWOLMagicPacket", {"macAddress": "aa:bb:cc:dd:ee:ff"}) in by_method
    assert ("mountWithHTTP", {"url": "http://lab/os.iso", "mode": "CDROM"}) in by_method
    assert ("mountWithStorage", {"filename": "disk.img", "mode": "Disk"}) in by_method
    assert ("mountBuiltInImage", {"filename": "helper.iso"}) in by_method
    assert ("unmountImage", None) in by_method
    assert ("wheelReport", {"wheelY": 3}) in by_method
    # Ctrl (0x01) | Alt (0x04) = 0x05, Delete = 0x4C
    assert ("keyboardReport", {"modifier": 0x05, "keys": [0x4C]}) in by_method
    # F2 = 0x3B
    assert ("keyboardReport", {"modifier": 0x00, "keys": [0x3B]}) in by_method
    # Right click sequence: move(0), press(2), release(0)
    assert ("absMouseReport", {"x": 1000, "y": 2000, "buttons": 2}) in by_method
    # 'H' = shift (0x02) + 0x0B
    assert ("keyboardReport", {"modifier": 0x02, "keys": [0x0B]}) in by_method


async def test_power_long_press_sets_high_then_low(aiohttp_server: Any) -> None:
    mock, base_url = await _start_server(aiohttp_server, password=None)

    async with PicoKVMClient(base_url) as client:
        await client.async_trigger_power_long(duration=0.01)

        with pytest.raises(ValueError):
            await client.async_trigger_power_long(duration=0)
        with pytest.raises(ValueError):
            await client.async_set_io_status("invalid", True)  # type: ignore[arg-type]

    io_calls = [(c["method"], c.get("params")) for c in mock.rpc_calls]
    assert io_calls == [
        ("setIOStatus", {"ioName": "power", "status": True}),
        ("setIOStatus", {"ioName": "power", "status": False}),
    ]


async def test_hid_validation_errors(aiohttp_server: Any) -> None:
    _, base_url = await _start_server(aiohttp_server, password=None)

    async with PicoKVMClient(base_url) as client:
        with pytest.raises(ValueError):
            await client.async_type_text("café")
        with pytest.raises(ValueError):
            await client.async_key_press("NonExistentKey")
        with pytest.raises(ValueError):
            await client.async_key_combo("Bogus+Del")
        with pytest.raises(ValueError):
            await client.async_click(0, 0, button="side")
        with pytest.raises(ValueError):
            await client.async_mount_with_http("http://x/y.iso", mode="floppy")  # type: ignore[arg-type]


def test_integration_metadata_files() -> None:
    """Validate manifest.json, strings.json, translations/en.json, and hacs.json."""
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((_PKG_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["domain"] == "picokvm"
    assert manifest["config_flow"] is True
    assert manifest["requirements"] == []
    assert manifest["categories"]
    # Hassfest requires domain, name first, remaining keys sorted alphabetically.
    keys = list(manifest.keys())
    assert keys[:2] == ["domain", "name"]
    assert keys[2:] == sorted(keys[2:])

    brand_dir = _PKG_DIR / "brand"
    for filename in ("icon.png", "icon@2x.png", "logo.png", "logo@2x.png"):
        assert (brand_dir / filename).is_file()

    strings = json.loads((_PKG_DIR / "strings.json").read_text(encoding="utf-8"))
    en = json.loads((_PKG_DIR / "translations" / "en.json").read_text(encoding="utf-8"))
    assert strings == en

    hacs = json.loads((root / "hacs.json").read_text(encoding="utf-8"))
    assert hacs["name"] == "Luckfox PicoKVM"
