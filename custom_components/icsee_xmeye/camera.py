"""Kamerabild (Schnappschuss per DVRIP) und Livestream (RTSP)."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KameraConfigEntry
from .const import CONF_STREAM, DEFAULT_STREAM, PTZ_COMMANDS
from .coordinator import KameraCoordinator
from .entity import KameraEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KameraConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([KameraCamera(entry.runtime_data, entry.options.get(CONF_STREAM, DEFAULT_STREAM))])

    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        "ptz",
        {
            vol.Required("command"): vol.In(PTZ_COMMANDS),
            vol.Optional("duration", default=0.5): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=10)),
            vol.Optional("speed", default=5): vol.All(vol.Coerce(int), vol.Range(min=1, max=8)),
        },
        "async_ptz",
    )
    preset_schema = {vol.Required("preset"): vol.All(vol.Coerce(int), vol.Range(min=1, max=255))}
    platform.async_register_entity_service("goto_preset", preset_schema, "async_goto_preset")
    platform.async_register_entity_service("set_preset", preset_schema, "async_set_preset")


class KameraCamera(KameraEntity, Camera):
    _attr_name = None

    def __init__(self, coordinator: KameraCoordinator, stream: str) -> None:
        KameraEntity.__init__(self, coordinator, "camera")
        Camera.__init__(self)
        self._stream = stream
        if stream != "none":
            self._attr_supported_features = CameraEntityFeature.STREAM
        self._attr_brand = "Xiongmai"
        self._attr_model = coordinator.caps.get("model")

    async def async_camera_image(self, width: int | None = None, height: int | None = None) -> bytes | None:
        return await self.coordinator.async_snapshot()

    async def stream_source(self) -> str | None:
        if self._stream == "none":
            return None
        c = self.coordinator
        ch = 0 if self._stream == "main" else 1
        return (f"rtsp://{c.cam.host}:554/user={c.user}&password={c.password}"
                f"&channel=1&stream={ch}.sdp?real_stream")

    @property
    def extra_state_attributes(self) -> dict:
        info = self.section("info") or {}
        return {"verbundene_ip": info.get("connected_ip"), "ptz": bool(self.coordinator.caps.get("ptz"))}

    def _need_ptz(self) -> None:
        if not self.coordinator.caps.get("ptz"):
            raise ServiceValidationError(f"{self.coordinator.config_entry.title} unterstützt kein PTZ")

    async def async_ptz(self, command: str, duration: float, speed: int) -> None:
        self._need_ptz()
        await self.coordinator.async_ptz(command, duration, speed)

    async def async_goto_preset(self, preset: int) -> None:
        self._need_ptz()
        await self.coordinator.async_preset("GotoPreset", preset)

    async def async_set_preset(self, preset: int) -> None:
        self._need_ptz()
        await self.coordinator.async_preset("SetPreset", preset)
