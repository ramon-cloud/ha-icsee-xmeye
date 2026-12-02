"""Diagnose-Sensoren."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KameraConfigEntry
from .coordinator import KameraCoordinator
from .entity import KameraEntity


@dataclass(frozen=True, kw_only=True)
class KameraSensorDescription(SensorEntityDescription):
    field: str


SENSORS: tuple[KameraSensorDescription, ...] = (
    KameraSensorDescription(
        key="uptime", translation_key="uptime", field="uptime_min",
        device_class=SensorDeviceClass.DURATION, native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.HOURS, suggested_display_precision=1,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    KameraSensorDescription(key="connected_ip", translation_key="connected_ip", field="connected_ip",
                            entity_category=EntityCategory.DIAGNOSTIC),
    KameraSensorDescription(key="lan_ip", translation_key="lan_ip", field="lan_ip",
                            entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False),
    KameraSensorDescription(key="wifi_ip", translation_key="wifi_ip", field="wifi_ip",
                            entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False),
    KameraSensorDescription(key="wifi_ssid", translation_key="wifi_ssid", field="wifi_ssid",
                            entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False),
    KameraSensorDescription(key="firmware", translation_key="firmware", field="firmware",
                            entity_category=EntityCategory.DIAGNOSTIC, entity_registry_enabled_default=False),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KameraConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coord = entry.runtime_data
    async_add_entities(KameraSensor(coord, d) for d in SENSORS)


class KameraSensor(KameraEntity, SensorEntity):
    entity_description: KameraSensorDescription

    def __init__(self, coordinator: KameraCoordinator, description: KameraSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        v = (self.section("info") or {}).get(self.entity_description.field)
        return v if v not in ("", None) else None
