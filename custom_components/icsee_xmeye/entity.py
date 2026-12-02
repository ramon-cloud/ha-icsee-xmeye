"""Basis-Entität."""
from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import KameraCoordinator


class KameraEntity(CoordinatorEntity[KameraCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: KameraCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        caps = coordinator.caps
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.title,
            manufacturer="Xiongmai",
            model=caps.get("model"),
            hw_version=caps.get("hardware"),
            sw_version=caps.get("firmware"),
            serial_number=entry.unique_id,
        )

    def section(self, name: str) -> dict[str, Any] | None:
        data = self.coordinator.data or {}
        return data.get(name)
