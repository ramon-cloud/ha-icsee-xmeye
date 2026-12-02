"""Tasten: Neustart, Uhrzeit, PTZ-Richtungen."""
from __future__ import annotations

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KameraConfigEntry
from .const import PTZ_DIRECTIONS
from .coordinator import KameraCoordinator
from .entity import KameraEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KameraConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coord = entry.runtime_data
    entities: list[ButtonEntity] = [RebootButton(coord), SyncTimeButton(coord)]
    if coord.caps.get("ptz"):
        entities += [PtzButton(coord, key, cmd) for key, cmd in PTZ_DIRECTIONS.items()]
    async_add_entities(entities)


class RebootButton(KameraEntity, ButtonEntity):
    _attr_device_class = ButtonDeviceClass.RESTART
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: KameraCoordinator) -> None:
        super().__init__(coordinator, "reboot")

    @property
    def available(self) -> bool:
        return True  # Neustart soll auch bei Störungen versucht werden können

    async def async_press(self) -> None:
        await self.coordinator.async_reboot()


class SyncTimeButton(KameraEntity, ButtonEntity):
    _attr_translation_key = "sync_time"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: KameraCoordinator) -> None:
        super().__init__(coordinator, "sync_time")

    async def async_press(self) -> None:
        await self.coordinator.async_sync_time()


class PtzButton(KameraEntity, ButtonEntity):
    def __init__(self, coordinator: KameraCoordinator, key: str, command: str) -> None:
        super().__init__(coordinator, f"ptz_{key}")
        self._attr_translation_key = f"ptz_{key}"
        self._command = command

    async def async_press(self) -> None:
        await self.coordinator.async_ptz(self._command, 0.5, 5)
