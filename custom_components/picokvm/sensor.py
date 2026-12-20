"""Sensor platform for the Luckfox PicoKVM integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PicoKVMConfigEntry
from .coordinator import PicoKVMDataUpdateCoordinator
from .entity import PicoKVMEntity
from .models import PicoKVMData


@dataclass(frozen=True, kw_only=True)
class PicoKVMSensorEntityDescription(SensorEntityDescription):
    """Describes a Luckfox PicoKVM sensor entity."""

    value_fn: Callable[[PicoKVMData], Any]


SENSOR_DESCRIPTIONS: tuple[PicoKVMSensorEntityDescription, ...] = (
    PicoKVMSensorEntityDescription(
        key="video_resolution",
        translation_key="video_resolution",
        icon="mdi:monitor-screenshot",
        value_fn=lambda data: data.video.resolution,
    ),
    PicoKVMSensorEntityDescription(
        key="video_fps",
        translation_key="video_fps",
        icon="mdi:speedometer",
        native_unit_of_measurement="fps",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda data: round(data.video.fps, 2) if data.video.ready else 0.0,
    ),
    PicoKVMSensorEntityDescription(
        key="video_error",
        translation_key="video_error",
        icon="mdi:alert-circle-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.video.error or "none",
    ),
    PicoKVMSensorEntityDescription(
        key="usb_state",
        translation_key="usb_state",
        icon="mdi:usb-port",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.usb.state if data.usb is not None else None,
    ),
    PicoKVMSensorEntityDescription(
        key="video_width",
        translation_key="video_width",
        icon="mdi:arrow-expand-horizontal",
        native_unit_of_measurement="px",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.video.width,
    ),
    PicoKVMSensorEntityDescription(
        key="video_height",
        translation_key="video_height",
        icon="mdi:arrow-expand-vertical",
        native_unit_of_measurement="px",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: data.video.height,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PicoKVMConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Luckfox PicoKVM sensors from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        PicoKVMSensor(coordinator, description) for description in SENSOR_DESCRIPTIONS
    )


class PicoKVMSensor(PicoKVMEntity, SensorEntity):
    """Representation of a Luckfox PicoKVM sensor."""

    entity_description: PicoKVMSensorEntityDescription

    def __init__(
        self,
        coordinator: PicoKVMDataUpdateCoordinator,
        description: PicoKVMSensorEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the sensor value."""
        return self.entity_description.value_fn(self.coordinator.data)
