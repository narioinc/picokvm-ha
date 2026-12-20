"""Button platform for the Luckfox PicoKVM integration."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PicoKVMConfigEntry
from .api import PicoKVMClient
from .coordinator import PicoKVMDataUpdateCoordinator
from .entity import PicoKVMEntity
from .exceptions import PicoKVMError


@dataclass(frozen=True, kw_only=True)
class PicoKVMButtonEntityDescription(ButtonEntityDescription):
    """Describes a Luckfox PicoKVM button entity."""

    press_fn: Callable[[PicoKVMClient], Awaitable[None]]
    refresh_after: bool = True


BUTTON_DESCRIPTIONS: tuple[PicoKVMButtonEntityDescription, ...] = (
    PicoKVMButtonEntityDescription(
        key="power",
        translation_key="power",
        icon="mdi:power",
        press_fn=lambda client: client.async_trigger_power(),
    ),
    PicoKVMButtonEntityDescription(
        key="power_long",
        translation_key="power_long",
        icon="mdi:power-off",
        press_fn=lambda client: client.async_trigger_power_long(),
    ),
    PicoKVMButtonEntityDescription(
        key="reset",
        translation_key="reset",
        device_class=ButtonDeviceClass.RESTART,
        icon="mdi:restart",
        press_fn=lambda client: client.async_trigger_reset(),
    ),
    PicoKVMButtonEntityDescription(
        key="usb_wakeup",
        translation_key="usb_wakeup",
        icon="mdi:usb-flash-drive",
        press_fn=lambda client: client.async_send_usb_wakeup_signal(),
    ),
    PicoKVMButtonEntityDescription(
        key="unmount_media",
        translation_key="unmount_media",
        icon="mdi:eject",
        press_fn=lambda client: client.async_unmount_image(),
    ),
    PicoKVMButtonEntityDescription(
        key="reboot_device",
        translation_key="reboot_device",
        device_class=ButtonDeviceClass.RESTART,
        entity_category=EntityCategory.CONFIG,
        press_fn=lambda client: client.async_reboot(force=False),
        refresh_after=False,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PicoKVMConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Luckfox PicoKVM buttons from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        PicoKVMButton(coordinator, description) for description in BUTTON_DESCRIPTIONS
    )


class PicoKVMButton(PicoKVMEntity, ButtonEntity):
    """Representation of a Luckfox PicoKVM button."""

    entity_description: PicoKVMButtonEntityDescription

    def __init__(
        self,
        coordinator: PicoKVMDataUpdateCoordinator,
        description: PicoKVMButtonEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    async def async_press(self) -> None:
        """Handle button press."""
        try:
            await self.entity_description.press_fn(self.coordinator.client)
        except PicoKVMError as err:
            raise HomeAssistantError(
                f"Failed to execute {self.entity_description.key} on PicoKVM: {err}"
            ) from err

        if self.entity_description.refresh_after:
            await self.coordinator.async_request_refresh()
