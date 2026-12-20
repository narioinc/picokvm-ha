"""Base entity for the Luckfox PicoKVM integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import PicoKVMDataUpdateCoordinator


class PicoKVMEntity(CoordinatorEntity[PicoKVMDataUpdateCoordinator]):
    """Base entity linked to a Luckfox PicoKVM device."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: PicoKVMDataUpdateCoordinator,
        key: str,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device_id)},
            name=coordinator.config_entry.title,
            manufacturer="Luckfox",
            model="PicoKVM",
            configuration_url=coordinator.client.base_url,
        )
