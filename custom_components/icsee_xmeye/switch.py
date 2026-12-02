"""Schalter: Erkennung, Bildlage, Einblendungen, NTP."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KameraConfigEntry
from .coordinator import KameraCoordinator
from .entity import KameraEntity


@dataclass(frozen=True, kw_only=True)
class KameraSwitchDescription(SwitchEntityDescription):
    section: str
    field: str
    supported_fn: Callable[[dict[str, Any]], bool] = lambda caps: True


SWITCHES: tuple[KameraSwitchDescription, ...] = (
    KameraSwitchDescription(key="motion", translation_key="motion", section="detect", field="motion"),
    KameraSwitchDescription(key="human", translation_key="human", section="detect", field="human",
                            supported_fn=lambda caps: caps.get("human", False)),
    KameraSwitchDescription(key="mirror", translation_key="mirror", section="image", field="mirror",
                            entity_category=EntityCategory.CONFIG),
    KameraSwitchDescription(key="flip", translation_key="flip", section="image", field="flip",
                            entity_category=EntityCategory.CONFIG),
    KameraSwitchDescription(key="blc", translation_key="blc", section="image", field="blc",
                            entity_category=EntityCategory.CONFIG),
    KameraSwitchDescription(key="flicker", translation_key="flicker", section="image", field="flicker",
                            entity_category=EntityCategory.CONFIG),
    KameraSwitchDescription(key="show_title", translation_key="show_title", section="osd", field="show_title",
                            entity_category=EntityCategory.CONFIG),
    KameraSwitchDescription(key="show_time", translation_key="show_time", section="osd", field="show_time",
                            entity_category=EntityCategory.CONFIG),
    KameraSwitchDescription(key="ntp", translation_key="ntp", section="time", field="ntp",
                            entity_category=EntityCategory.CONFIG),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KameraConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coord = entry.runtime_data
    async_add_entities(
        KameraSwitch(coord, d)
        for d in SWITCHES
        if d.supported_fn(coord.caps) and (coord.data or {}).get(d.section) is not None
    )


class KameraSwitch(KameraEntity, SwitchEntity):
    entity_description: KameraSwitchDescription

    def __init__(self, coordinator: KameraCoordinator, description: KameraSwitchDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        return super().available and self.section(self.entity_description.section) is not None

    @property
    def is_on(self) -> bool | None:
        v = (self.section(self.entity_description.section) or {}).get(self.entity_description.field)
        return None if v is None else bool(v)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_write(self.entity_description.section, {self.entity_description.field: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_write(self.entity_description.section, {self.entity_description.field: False})
