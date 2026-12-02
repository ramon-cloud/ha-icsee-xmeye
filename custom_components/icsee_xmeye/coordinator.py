"""Datenabruf und Steuerung je Kamera."""
from __future__ import annotations

import logging
import socket
import time
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import onvif
from .const import CONF_HOSTS, CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN
from .dvrip import Cam, DVRIPAuthError, DVRIPError
from .sections import read_all, read_caps, read_section, write_section

_LOGGER = logging.getLogger(__name__)


def _reachable(host: str, port: int, timeout: float = 1.5) -> bool:
    try:
        socket.create_connection((host, port), timeout=timeout).close()
        return True
    except OSError:
        return False


class KameraCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Eine Kamera, eine DVRIP-Verbindung, Ausweichen zwischen LAN- und WLAN-Adresse."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        d = entry.data
        self.user: str = d[CONF_USERNAME]
        self.password: str = d.get(CONF_PASSWORD, "")
        self.port: int = d[CONF_PORT]
        self.hosts: list[str] = [d[CONF_HOST]] + [h for h in d.get(CONF_HOSTS, []) if h != d[CONF_HOST]]
        self.cam = Cam(self.hosts[0], self.user, self.password, self.port)
        self.caps: dict[str, Any] = {}

    # ------------------------------------------------------------ blockierend
    def _failover(self) -> None:
        """Alle bekannten Adressen der Kamera durchprobieren."""
        last: Exception | None = None
        order = [self.cam.host] + [h for h in self.hosts if h != self.cam.host]
        for host in order:
            self.cam.close()
            self.cam.host = host
            try:
                self.cam.login()
            except DVRIPAuthError:
                raise
            except DVRIPError as err:
                last = err
                continue
            if host != order[0]:
                _LOGGER.info("%s: weiche auf Adresse %s aus", self.config_entry.title, host)
            return
        self.cam.host = order[0]
        raise last or DVRIPError("Keine Adresse erreichbar")

    def _fetch(self) -> dict[str, Any]:
        try:
            if not self.caps:
                self.caps = read_caps(self.cam)
            data = read_all(self.cam, self.caps)
        except DVRIPAuthError:
            raise
        except DVRIPError:
            self._failover()
            if not self.caps:
                self.caps = read_caps(self.cam)
            data = read_all(self.cam, self.caps)
        info = data.get("info") or {}
        for host in (info.get("lan_ip"), info.get("wifi_ip")):
            if host and host not in self.hosts:
                self.hosts.append(host)
        return data

    def _reboot(self) -> str:
        errors = []
        for host in [self.cam.host] + [h for h in self.hosts if h != self.cam.host]:
            if not _reachable(host, 8899):
                errors.append(f"{host}: ONVIF-Port nicht erreichbar")
                continue
            try:
                onvif.reboot(host, self.user, self.password)
                self.cam.close()
                return host
            except onvif.OnvifError as err:
                errors.append(f"{host}: {err}")
        # Rückfall: DVRIP (wird von manchen Firmwares ignoriert)
        try:
            self.cam.machine("Reboot")
            self.cam.close()
            return self.cam.host
        except DVRIPError as err:
            errors.append(str(err))
        raise DVRIPError("; ".join(errors))

    def _ptz_move(self, command: str, duration: float, speed: int) -> None:
        self.cam.ptz(command, start=True, step=speed)
        time.sleep(max(0.1, min(duration, 10)))
        self.cam.ptz(command, start=False, step=speed)

    def _write(self, section: str, values: dict[str, Any]) -> tuple[bool, dict | None]:
        reboot = write_section(self.cam, section, values)
        return reboot, read_section(self.cam, section, self.caps)

    # ------------------------------------------------------------ async
    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.hass.async_add_executor_job(self._fetch)
        except DVRIPAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except DVRIPError as err:
            raise UpdateFailed(f"Kamera nicht erreichbar: {err}") from err

    async def _run(self, func, *args):
        try:
            return await self.hass.async_add_executor_job(func, *args)
        except (DVRIPError, onvif.OnvifError, ValueError, KeyError, IndexError) as err:
            raise HomeAssistantError(f"{self.config_entry.title}: {err}") from err

    async def async_write(self, section: str, values: dict[str, Any]) -> None:
        reboot, new = await self._run(self._write, section, values)
        if reboot:
            _LOGGER.warning("%s: Änderung wird erst nach einem Neustart der Kamera aktiv",
                            self.config_entry.title)
        if self.data is not None:
            self.async_set_updated_data({**self.data, section: new})

    async def async_snapshot(self) -> bytes | None:
        try:
            return await self.hass.async_add_executor_job(self.cam.snapshot)
        except DVRIPError as err:
            _LOGGER.debug("%s: Schnappschuss fehlgeschlagen: %s", self.config_entry.title, err)
            return None

    async def async_reboot(self) -> None:
        host = await self._run(self._reboot)
        _LOGGER.info("%s: Neustart über %s ausgelöst", self.config_entry.title, host)

    async def async_sync_time(self) -> None:
        await self._run(self.cam.set_time, dt_util.now().strftime("%Y-%m-%d %H:%M:%S"))

    async def async_ptz(self, command: str, duration: float, speed: int) -> None:
        await self._run(self._ptz_move, command, duration, speed)

    async def async_preset(self, action: str, preset: int) -> None:
        await self._run(lambda: self.cam.ptz(action, preset=preset))
