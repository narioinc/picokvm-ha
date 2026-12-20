"""DataUpdateCoordinator for the Luckfox PicoKVM integration."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import PicoKVMClient
from .const import DOMAIN
from .exceptions import (
    PicoKVMAuthError,
    PicoKVMConnectionError,
    PicoKVMRpcError,
)
from .models import KeyboardLedState, PicoKVMData, UsbState

_LOGGER = logging.getLogger(__name__)

_RPC_METHOD_NOT_FOUND = -32601


class PicoKVMDataUpdateCoordinator(DataUpdateCoordinator[PicoKVMData]):
    """Coordinator that polls telemetry from a Luckfox PicoKVM device."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        client: PicoKVMClient,
        device_id: str,
        config_entry: ConfigEntry,
        update_interval: timedelta,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN}_{device_id}",
            update_interval=update_interval,
        )
        self.client = client
        self.device_id = device_id

    async def _async_update_data(self) -> PicoKVMData:
        """Fetch latest video, USB, and keyboard LED state from the PicoKVM."""
        try:
            video = await self.client.async_get_video_state()
        except PicoKVMAuthError as err:
            raise ConfigEntryAuthFailed(
                "Authentication with Luckfox PicoKVM failed; please re-authenticate."
            ) from err
        except (PicoKVMConnectionError, PicoKVMRpcError) as err:
            raise UpdateFailed(f"Error communicating with PicoKVM: {err}") from err

        usb: UsbState | None = None
        try:
            usb = await self.client.async_get_usb_state()
        except PicoKVMAuthError as err:
            raise ConfigEntryAuthFailed(
                "Authentication with Luckfox PicoKVM failed; please re-authenticate."
            ) from err
        except PicoKVMRpcError as err:
            if err.code != _RPC_METHOD_NOT_FOUND:
                _LOGGER.debug("getUSBState RPC failed: %s", err)
        except PicoKVMConnectionError as err:
            raise UpdateFailed(f"Error reading USB state from PicoKVM: {err}") from err

        keyboard_leds: KeyboardLedState | None = None
        try:
            keyboard_leds = await self.client.async_get_keyboard_led_state()
        except PicoKVMAuthError as err:
            raise ConfigEntryAuthFailed(
                "Authentication with Luckfox PicoKVM failed; please re-authenticate."
            ) from err
        except PicoKVMRpcError as err:
            if err.code != _RPC_METHOD_NOT_FOUND:
                _LOGGER.debug("getKeyboardLedState RPC failed: %s", err)
        except PicoKVMConnectionError as err:
            raise UpdateFailed(
                f"Error reading keyboard LED state from PicoKVM: {err}"
            ) from err

        return PicoKVMData(
            device_id=self.device_id,
            video=video,
            usb=usb,
            keyboard_leds=keyboard_leds,
        )
