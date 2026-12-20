"""The Luckfox PicoKVM integration."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .api import PicoKVMClient
from .const import (
    ATTR_BUTTON,
    ATTR_COMBO,
    ATTR_DELAY_MS,
    ATTR_DEVICE_ID,
    ATTR_DURATION,
    ATTR_FILENAME,
    ATTR_KEY,
    ATTR_MAC_ADDRESS,
    ATTR_METHOD,
    ATTR_MODE,
    ATTR_PARAMS,
    ATTR_TEXT,
    ATTR_URL,
    ATTR_X,
    ATTR_Y,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    CONF_VERIFY_SSL,
    DEFAULT_POWER_LONG_PRESS_DURATION,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    MAX_POWER_LONG_PRESS_DURATION,
    MEDIA_MODE_CDROM,
    MEDIA_MODE_DISK,
    MIN_POWER_LONG_PRESS_DURATION,
    SERVICE_CLICK,
    SERVICE_KEY_COMBO,
    SERVICE_KEY_PRESS,
    SERVICE_MOUNT_BUILT_IN,
    SERVICE_MOUNT_HTTP,
    SERVICE_MOUNT_STORAGE,
    SERVICE_POWER_LONG_PRESS,
    SERVICE_RPC,
    SERVICE_SEND_WOL,
    SERVICE_TYPE_TEXT,
    SERVICE_UNMOUNT_IMAGE,
)
from .coordinator import PicoKVMDataUpdateCoordinator
from .exceptions import (
    PicoKVMAuthError,
    PicoKVMConnectionError,
    PicoKVMError,
    PicoKVMRpcError,
)

_LOGGER = logging.getLogger(__name__)

type PicoKVMConfigEntry = ConfigEntry[PicoKVMDataUpdateCoordinator]

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SENSOR,
]

_ALL_SERVICES: tuple[str, ...] = (
    SERVICE_POWER_LONG_PRESS,
    SERVICE_TYPE_TEXT,
    SERVICE_KEY_PRESS,
    SERVICE_KEY_COMBO,
    SERVICE_CLICK,
    SERVICE_SEND_WOL,
    SERVICE_MOUNT_HTTP,
    SERVICE_MOUNT_STORAGE,
    SERVICE_MOUNT_BUILT_IN,
    SERVICE_UNMOUNT_IMAGE,
    SERVICE_RPC,
)


async def async_setup_entry(hass: HomeAssistant, entry: PicoKVMConfigEntry) -> bool:
    """Set up Luckfox PicoKVM from a config entry."""
    url: str = entry.data[CONF_URL]
    password: str | None = entry.data.get(CONF_PASSWORD) or None
    verify_ssl: bool = bool(entry.data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL))
    scan_interval: int = int(
        entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    )

    client = PicoKVMClient(url, password=password, verify_ssl=verify_ssl)
    try:
        if password:
            await client.async_login()
        device_id = await client.async_get_device_id()
    except PicoKVMAuthError as err:
        await client.async_close()
        raise ConfigEntryAuthFailed(
            "Authentication with Luckfox PicoKVM failed; please re-authenticate."
        ) from err
    except (PicoKVMConnectionError, PicoKVMRpcError) as err:
        await client.async_close()
        raise ConfigEntryNotReady(
            f"Unable to connect to Luckfox PicoKVM at {url}: {err}"
        ) from err

    coordinator = PicoKVMDataUpdateCoordinator(
        hass,
        client=client,
        device_id=device_id,
        config_entry=entry,
        update_interval=timedelta(seconds=scan_interval),
    )

    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await client.async_close()
        raise

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _async_register_services(hass)
    return True


async def _async_options_updated(
    hass: HomeAssistant, entry: PicoKVMConfigEntry
) -> None:
    """Reload the config entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: PicoKVMConfigEntry) -> bool:
    """Unload a Luckfox PicoKVM config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.client.async_close()

    remaining = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.entry_id != entry.entry_id and hasattr(e, "runtime_data") and e.runtime_data is not None
    ]
    if not remaining:
        for service_name in _ALL_SERVICES:
            if hass.services.has_service(DOMAIN, service_name):
                hass.services.async_remove(DOMAIN, service_name)

    return unload_ok


def _resolve_coordinator(
    hass: HomeAssistant, call: ServiceCall
) -> PicoKVMDataUpdateCoordinator:
    """Resolve the target PicoKVMDataUpdateCoordinator from a service call."""
    device_id: str | None = call.data.get(ATTR_DEVICE_ID)
    loaded_entries: list[PicoKVMConfigEntry] = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if getattr(e, "runtime_data", None) is not None
    ]

    if not loaded_entries:
        raise ServiceValidationError("No Luckfox PicoKVM devices are configured.")

    if device_id is None:
        if len(loaded_entries) == 1:
            return loaded_entries[0].runtime_data
        raise ServiceValidationError(
            "Multiple Luckfox PicoKVM devices are configured; please specify device_id."
        )

    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get(device_id)
    if device is None:
        raise ServiceValidationError(f"Device {device_id!r} not found.")

    for entry in loaded_entries:
        if entry.entry_id in device.config_entries:
            return entry.runtime_data

    raise ServiceValidationError(
        f"Device {device_id!r} is not associated with a loaded Luckfox PicoKVM entry."
    )


def _async_register_services(hass: HomeAssistant) -> None:
    """Register PicoKVM domain services once."""
    if hass.services.has_service(DOMAIN, SERVICE_TYPE_TEXT):
        return

    async def _handle_power_long_press(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call)
        duration: float = float(
            call.data.get(ATTR_DURATION, DEFAULT_POWER_LONG_PRESS_DURATION)
        )
        try:
            await coordinator.client.async_trigger_power_long(duration=duration)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except PicoKVMError as err:
            raise HomeAssistantError(
                f"Failed to execute power long press: {err}"
            ) from err
        await coordinator.async_request_refresh()

    async def _handle_type_text(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call)
        try:
            await coordinator.client.async_type_text(
                call.data[ATTR_TEXT],
                delay_ms=call.data.get(ATTR_DELAY_MS, 5.0),
            )
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except PicoKVMError as err:
            raise HomeAssistantError(f"Failed to type text: {err}") from err

    async def _handle_key_press(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call)
        try:
            await coordinator.client.async_key_press(call.data[ATTR_KEY])
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except PicoKVMError as err:
            raise HomeAssistantError(f"Failed to send key press: {err}") from err

    async def _handle_key_combo(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call)
        try:
            await coordinator.client.async_key_combo(call.data[ATTR_COMBO])
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except PicoKVMError as err:
            raise HomeAssistantError(f"Failed to send key combo: {err}") from err

    async def _handle_click(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call)
        try:
            await coordinator.client.async_click(
                call.data[ATTR_X],
                call.data[ATTR_Y],
                button=call.data.get(ATTR_BUTTON, "left"),
            )
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except PicoKVMError as err:
            raise HomeAssistantError(f"Failed to send mouse click: {err}") from err

    async def _handle_send_wol(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call)
        try:
            await coordinator.client.async_send_wol_magic_packet(
                call.data[ATTR_MAC_ADDRESS]
            )
        except PicoKVMError as err:
            raise HomeAssistantError(f"Failed to send WoL magic packet: {err}") from err

    async def _handle_mount_http(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call)
        try:
            await coordinator.client.async_mount_with_http(
                call.data[ATTR_URL],
                mode=call.data.get(ATTR_MODE, MEDIA_MODE_CDROM),
            )
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except PicoKVMError as err:
            raise HomeAssistantError(f"Failed to mount HTTP image: {err}") from err

    async def _handle_mount_storage(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call)
        try:
            await coordinator.client.async_mount_with_storage(
                call.data[ATTR_FILENAME],
                mode=call.data.get(ATTR_MODE, MEDIA_MODE_CDROM),
            )
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except PicoKVMError as err:
            raise HomeAssistantError(f"Failed to mount storage image: {err}") from err

    async def _handle_mount_built_in(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call)
        try:
            await coordinator.client.async_mount_built_in_image(
                call.data[ATTR_FILENAME]
            )
        except PicoKVMError as err:
            raise HomeAssistantError(f"Failed to mount built-in image: {err}") from err

    async def _handle_unmount_image(call: ServiceCall) -> None:
        coordinator = _resolve_coordinator(hass, call)
        try:
            await coordinator.client.async_unmount_image()
        except PicoKVMError as err:
            raise HomeAssistantError(f"Failed to unmount image: {err}") from err

    async def _handle_rpc(call: ServiceCall) -> ServiceResponse:
        coordinator = _resolve_coordinator(hass, call)
        method: str = call.data[ATTR_METHOD]
        params: dict[str, Any] = call.data.get(ATTR_PARAMS) or {}
        try:
            result = await coordinator.client.async_rpc(method, **params)
        except PicoKVMError as err:
            raise HomeAssistantError(f"RPC {method!r} failed: {err}") from err
        return {"result": result}

    hass.services.async_register(
        DOMAIN,
        SERVICE_POWER_LONG_PRESS,
        _handle_power_long_press,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_DEVICE_ID): cv.string,
                vol.Optional(
                    ATTR_DURATION, default=DEFAULT_POWER_LONG_PRESS_DURATION
                ): vol.All(
                    vol.Coerce(float),
                    vol.Range(
                        min=MIN_POWER_LONG_PRESS_DURATION,
                        max=MAX_POWER_LONG_PRESS_DURATION,
                    ),
                ),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_TYPE_TEXT,
        _handle_type_text,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_DEVICE_ID): cv.string,
                vol.Required(ATTR_TEXT): cv.string,
                vol.Optional(ATTR_DELAY_MS, default=5.0): vol.All(
                    vol.Coerce(float), vol.Range(min=0.0, max=1000.0)
                ),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_KEY_PRESS,
        _handle_key_press,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_DEVICE_ID): cv.string,
                vol.Required(ATTR_KEY): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_KEY_COMBO,
        _handle_key_combo,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_DEVICE_ID): cv.string,
                vol.Required(ATTR_COMBO): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CLICK,
        _handle_click,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_DEVICE_ID): cv.string,
                vol.Required(ATTR_X): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=32767)
                ),
                vol.Required(ATTR_Y): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=32767)
                ),
                vol.Optional(ATTR_BUTTON, default="left"): vol.In(
                    ("left", "right", "middle")
                ),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_WOL,
        _handle_send_wol,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_DEVICE_ID): cv.string,
                vol.Required(ATTR_MAC_ADDRESS): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_MOUNT_HTTP,
        _handle_mount_http,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_DEVICE_ID): cv.string,
                vol.Required(ATTR_URL): cv.url,
                vol.Optional(ATTR_MODE, default=MEDIA_MODE_CDROM): vol.In(
                    (MEDIA_MODE_CDROM, MEDIA_MODE_DISK)
                ),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_MOUNT_STORAGE,
        _handle_mount_storage,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_DEVICE_ID): cv.string,
                vol.Required(ATTR_FILENAME): cv.string,
                vol.Optional(ATTR_MODE, default=MEDIA_MODE_CDROM): vol.In(
                    (MEDIA_MODE_CDROM, MEDIA_MODE_DISK)
                ),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_MOUNT_BUILT_IN,
        _handle_mount_built_in,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_DEVICE_ID): cv.string,
                vol.Required(ATTR_FILENAME): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_UNMOUNT_IMAGE,
        _handle_unmount_image,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_DEVICE_ID): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_RPC,
        _handle_rpc,
        schema=vol.Schema(
            {
                vol.Optional(ATTR_DEVICE_ID): cv.string,
                vol.Required(ATTR_METHOD): cv.string,
                vol.Optional(ATTR_PARAMS, default={}): dict,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
