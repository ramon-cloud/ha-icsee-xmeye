"""Auswahl: Tag/Nacht-Modus, Weißlicht-Modus."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KameraConfigEntry
from .const import DAYNIGHT_OPTIONS, LIGHT_MODES
from .coordinator import KameraCoordinator
from .entity import KameraEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KameraConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coord = entry.runtime_data
    data = coord.data or {}
    entities: list[SelectEntity] = []
    if data.get("image") is not None:
        entities.append(DayNightSelect(coord))
    if coord.caps.get("white_light") and data.get("light") is not None:
        entities.append(LightModeSelect(coord))
    async_add_entities(entities)


class DayNightSelect(KameraEntity, SelectEntity):
    _attr_translation_key = "daynight"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = list(DAYNIGHT_OPTIONS)

    def __init__(self, coordinator: KameraCoordinator) -> None:
        super().__init__(coordinator, "daynight")

    @property
    def available(self) -> bool:
        return super().available and self.section("image") is not None

    @property
    def current_option(self) -> str | None:
        v = (self.section("image") or {}).get("daynight")
        return next((k for k, n in DAYNIGHT_OPTIONS.items() if n == v), None)

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_write("image", {"daynight": DAYNIGHT_OPTIONS[option]})


class LightModeSelect(KameraEntity, SelectEntity):
    _attr_translation_key = "light_mode"
    _attr_options = list(LIGHT_MODES)

    def __init__(self, coordinator: KameraCoordinator) -> None:
        super().__init__(coordinator, "light_mode")

    @property
    def available(self) -> bool:
        return super().available and self.section("light") is not None

    @property
    def current_option(self) -> str | None:
        v = (self.section("light") or {}).get("mode")
        return next((k for k, n in LIGHT_MODES.items() if n == v), None)

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_write("light", {"mode": LIGHT_MODES[option]})
