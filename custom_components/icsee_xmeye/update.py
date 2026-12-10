"""Update-Entität: neue Versionen der Integration aus GitLab installieren.

Erstellt von Ramon Pfeiffer.
"""
from __future__ import annotations

from datetime import timedelta
import io
import logging
import os
import shutil
import tarfile
import tempfile
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.components.update import UpdateEntity, UpdateEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.loader import async_get_integration

from . import KameraConfigEntry
from .const import (
    CONF_GITEA_TOKEN,
    CONF_GITLAB_TOKEN,
    DOMAIN,
    REPO_API,
    REPO_NAME,
    REPO_OWNER,
    REPO_RELEASES,
    REPO_URL,
)

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(hours=6)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KameraConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    # Nur ein Update-Eintrag für die ganze Integration: beim ältesten aktiven Eintrag.
    active = [e for e in hass.config_entries.async_entries(DOMAIN) if not e.disabled_by]
    if not active or min(active, key=lambda e: e.entry_id).entry_id != entry.entry_id:
        return
    integration = await async_get_integration(hass, DOMAIN)
    async_add_entities([IntegrationUpdate(hass, str(integration.version))], True)


def _install_archive(data: bytes, target: str) -> None:
    """Quellarchiv entpacken und custom_components/icsee_xmeye austauschen."""
    marker = f"/custom_components/{DOMAIN}/"
    # Arbeitsordner außerhalb von custom_components, damit HA dort nichts Fremdes findet
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.dirname(target))) as tmp:
        new_dir = os.path.join(tmp, "neu")
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            members = []
            for m in tar.getmembers():
                idx = m.name.find(marker)
                if idx < 0:
                    continue
                m.name = m.name[idx + len(marker):]
                if m.name:
                    members.append(m)
            if not any(m.name == "manifest.json" for m in members):
                raise HomeAssistantError("Archiv enthält keine gültige Integration")
            tar.extractall(new_dir, members=members, filter="data")
        old_dir = os.path.join(tmp, "alt")
        shutil.move(target, old_dir)
        try:
            shutil.move(new_dir, target)
        except OSError:
            shutil.move(old_dir, target)  # alte Version wiederherstellen
            raise


class IntegrationUpdate(UpdateEntity):
    """Zeigt neue Releases im GitLab-Repo und installiert sie."""

    _attr_has_entity_name = True
    _attr_translation_key = "integration"
    _attr_title = "iCSee/XMEye"
    _attr_release_url = REPO_RELEASES
    _attr_supported_features = UpdateEntityFeature.INSTALL | UpdateEntityFeature.RELEASE_NOTES
    _attr_unique_id = f"{DOMAIN}_integration_update"

    def __init__(self, hass: HomeAssistant, installed: str) -> None:
        self.hass = hass
        self._attr_installed_version = installed
        self._attr_latest_version = installed
        self._tag: str | None = None
        self._notes: str | None = None
        self._restart_pending = False
        self._hint: str | None = None
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, "integration")},
            name="iCSee/XMEye",
            manufacturer="Ramon Pfeiffer",
            model="Home-Assistant-Integration",
            sw_version=installed,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=REPO_URL,
        )

    def _headers(self) -> dict[str, str]:
        """GitLab-Token aus den Optionen, nur nötig bei privatem Repo.

        Der alte Options-Schlüssel aus Gitea-Zeiten wird weiterhin gelesen.
        """
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            token = entry.options.get(CONF_GITLAB_TOKEN) or entry.options.get(CONF_GITEA_TOKEN)
            if token:
                return {"PRIVATE-TOKEN": token}
        return {}

    async def async_update(self) -> None:
        session = async_get_clientsession(self.hass)
        token_headers = self._headers()
        # Ein abgelaufenes Token darf ein öffentliches Repo nicht blockieren:
        # bei 401/403 einmal ohne Token erneut versuchen.
        attempts = [token_headers, {}] if token_headers else [{}]
        releases: list[dict[str, Any]] | None = None
        for headers in attempts:
            try:
                async with session.get(
                    f"{REPO_API}/releases",
                    headers=headers,
                    params={"per_page": 20},
                    timeout=15,
                ) as resp:
                    if resp.status in (401, 403):
                        continue
                    if resp.status == 404:
                        self._hint = "Noch kein Release in GitLab"
                        return
                    resp.raise_for_status()
                    releases = await resp.json(content_type=None)
                    break
            except Exception as err:  # noqa: BLE001 – GitLab gerade nicht erreichbar
                _LOGGER.debug("Update-Prüfung fehlgeschlagen: %s", err)
                return
        if releases is None:
            self._hint = "Kein Zugriff auf das GitLab-Repo: Token in den Optionen eintragen"
            return
        release = next(
            (r for r in releases if not r.get("upcoming_release") and r.get("tag_name")),
            None,
        )
        if release is None:
            self._hint = "Noch kein Release in GitLab"
            return
        self._tag = release.get("tag_name")
        if self._tag:
            self._attr_latest_version = self._tag.lstrip("vV")
        self._notes = release.get("description") or None
        self._hint = None
        self._attr_release_summary = (release.get("name") or self._tag or "")[:255] or None

    async def async_release_notes(self) -> str | None:
        return self._notes

    async def async_install(self, version: str | None, backup: bool, **kwargs: Any) -> None:
        if not self._tag:
            raise HomeAssistantError("Kein Release in GitLab gefunden")
        session = async_get_clientsession(self.hass)
        url = f"{REPO_API}/repository/archive.tar.gz"
        token_headers = self._headers()
        attempts = [token_headers, {}] if token_headers else [{}]
        data: bytes | None = None
        for headers in attempts:
            try:
                async with session.get(
                    url, headers=headers, params={"sha": self._tag}, timeout=60
                ) as resp:
                    if resp.status in (401, 403):
                        continue
                    resp.raise_for_status()
                    data = await resp.read()
                    break
            except Exception as err:  # noqa: BLE001
                raise HomeAssistantError(f"Download von {url} fehlgeschlagen: {err}") from err
        if data is None:
            raise HomeAssistantError(
                f"Download von {url} verweigert – Token in den Optionen prüfen"
            )
        target = self.hass.config.path("custom_components", DOMAIN)
        await self.hass.async_add_executor_job(_install_archive, data, target)
        self._attr_installed_version = self._attr_latest_version
        self._restart_pending = True
        persistent_notification.async_create(
            self.hass,
            f"iCSee/XMEye wurde auf Version {self._attr_latest_version} aktualisiert. "
            "Bitte Home Assistant neu starten, damit die neue Version geladen wird.",
            title="iCSee/XMEye aktualisiert",
            notification_id=f"{DOMAIN}_restart",
        )
        self.async_write_ha_state()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "neustart_noetig": self._restart_pending,
            "quelle": f"{REPO_OWNER}/{REPO_NAME}",
            "hinweis": self._hint,
        }
