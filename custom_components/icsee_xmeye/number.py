"""Zahlenwerte: Bildparameter, Empfindlichkeit, Weißlicht."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KameraConfigEntry
from .coordinator import KameraCoordinator
from .entity import KameraEntity


@dataclass(frozen=True, kw_only=True)
class KameraNumberDescription(NumberEntityDescription):
    section: str
    field: str
    supported_fn: Callable[[dict[str, Any]], bool] = lambda caps: True


def _pct(key: str, section: str = "image", field: str | None = None, **kw) -> KameraNumberDescription:
    return KameraNumberDescription(
        key=key, translation_key=key, section=section, field=field or key,
        native_min_value=0, native_max_value=100, native_step=1,
        native_unit_of_measurement=PERCENTAGE, mode=NumberMode.SLIDER,
        entity_category=EntityCategory.CONFIG, **kw,
    )


NUMBERS: tuple[KameraNumberDescription, ...] = (
    _pct("brightness"),
    _pct("contrast"),
    _pct("saturation"),
    _pct("hue"),
    KameraNumberDescription(
        key="motion_level", translation_key="motion_level", section="detect", field="level",
        native_min_value=1, native_max_value=6, native_step=1, mode=NumberMode.SLIDER,
        entity_category=EntityCategory.CONFIG,
    ),
    _pct("light_brightness", section="light", field="brightness",
         supported_fn=lambda caps: caps.get("white_light", False)),
    KameraNumberDescription(
        key="light_duration", translation_key="light_duration", section="light", field="move_duration",
        native_min_value=5, native_max_value=600, native_step=5, mode=NumberMode.BOX,
        native_unit_of_measurement=UnitOfTime.SECONDS, entity_category=EntityCategory.CONFIG,
        supported_fn=lambda caps: caps.get("white_light", False),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KameraConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coord = entry.runtime_data
    async_add_entities(
        KameraNumber(coord, d)
        for d in NUMBERS
        if d.supported_fn(coord.caps) and (coord.data or {}).get(d.section) is not None
    )


class KameraNumber(KameraEntity, NumberEntity):
    entity_description: KameraNumberDescription

    def __init__(self, coordinator: KameraCoordinator, description: KameraNumberDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        return super().available and self.section(self.entity_description.section) is not None

    @property
    def native_value(self) -> float | None:
        return (self.section(self.entity_description.section) or {}).get(self.entity_description.field)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write(self.entity_description.section,
                                           {self.entity_description.field: int(value)})
