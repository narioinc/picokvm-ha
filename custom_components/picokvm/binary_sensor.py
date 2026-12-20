"""Binary sensor platform for the Luckfox PicoKVM integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PicoKVMConfigEntry
from .coordinator import PicoKVMDataUpdateCoordinator
from .entity import PicoKVMEntity
from .models import PicoKVMData


@dataclass(frozen=True, kw_only=True)
class PicoKVMBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describes a Luckfox PicoKVM binary sensor entity."""

    value_fn: Callable[[PicoKVMData], bool | None]


BINARY_SENSOR_DESCRIPTIONS: tuple[PicoKVMBinarySensorEntityDescription, ...] = (
    PicoKVMBinarySensorEntityDescription(
        key="video_ready",
        translation_key="video_ready",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        icon="mdi:video-input-hdmi",
        value_fn=lambda data: data.video.ready,
    ),
    PicoKVMBinarySensorEntityDescription(
        key="num_lock",
        translation_key="num_lock",
        icon="mdi:numeric",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: (
            data.keyboard_leds.num_lock if data.keyboard_leds is not None else None
        ),
    ),
    PicoKVMBinarySensorEntityDescription(
        key="caps_lock",
        translation_key="caps_lock",
        icon="mdi:apple-keyboard-caps",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: (
            data.keyboard_leds.caps_lock if data.keyboard_leds is not None else None
        ),
    ),
    PicoKVMBinarySensorEntityDescription(
        key="scroll_lock",
        translation_key="scroll_lock",
        icon="mdi:keyboard-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: (
            data.keyboard_leds.scroll_lock if data.keyboard_leds is not None else None
        ),
    ),
    PicoKVMBinarySensorEntityDescription(
        key="compose",
        translation_key="compose",
        icon="mdi:keyboard-variant",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: (
            data.keyboard_leds.compose if data.keyboard_leds is not None else None
        ),
    ),
    PicoKVMBinarySensorEntityDescription(
        key="kana",
        translation_key="kana",
        icon="mdi:ideogram-cjk",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: (
            data.keyboard_leds.kana if data.keyboard_leds is not None else None
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PicoKVMConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Luckfox PicoKVM binary sensors from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        PicoKVMBinarySensor(coordinator, description)
        for description in BINARY_SENSOR_DESCRIPTIONS
    )


class PicoKVMBinarySensor(PicoKVMEntity, BinarySensorEntity):
    """Representation of a Luckfox PicoKVM binary sensor."""

    entity_description: PicoKVMBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: PicoKVMDataUpdateCoordinator,
        description: PicoKVMBinarySensorEntityDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return true if the binary sensor is on."""
        return self.entity_description.value_fn(self.coordinator.data)
