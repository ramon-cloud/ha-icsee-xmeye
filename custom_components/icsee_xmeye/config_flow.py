"""Einrichtung: Kamera suchen oder IP eingeben, Zugangsdaten prüfen."""
from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_GITEA_TOKEN,
    CONF_GITLAB_TOKEN,
    CONF_HOSTS,
    CONF_SCAN_INTERVAL,
    CONF_STREAM,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_STREAM,
    DEFAULT_USER,
    DOMAIN,
    STREAM_OPTIONS,
)
from .dvrip import Cam, DVRIPAuthError, DVRIPError, discover, ip_from_hex

_LOGGER = logging.getLogger(__name__)

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class CannotConnect(Exception):
    """Kamera nicht erreichbar."""


class InvalidAuth(Exception):
    """Zugangsdaten falsch."""


async def _validate(hass: HomeAssistant, data: Mapping[str, Any]) -> dict[str, Any]:
    def run() -> dict[str, Any]:
        cam = Cam(data[CONF_HOST], data[CONF_USERNAME], data.get(CONF_PASSWORD) or "", data[CONF_PORT])
        try:
            cam.login()
            si = cam.info()
            hosts = [data[CONF_HOST]]
            for name in ("NetWork.NetCommon", "NetWork.Wifi"):
                try:
                    ip = ip_from_hex((cam.get(name) or {}).get("HostIP"))
                except DVRIPError:
                    continue
                if ip and ip not in hosts:
                    hosts.append(ip)
            nc_name = None
            try:
                nc_name = (cam.get("NetWork.NetCommon") or {}).get("HostName")
            except DVRIPError:
                pass
            return {"serial": si.get("SerialNo"), "model": si.get("DeviceModel"),
                    "hosts": hosts, "hostname": nc_name}
        finally:
            cam.close()

    try:
        info = await hass.async_add_executor_job(run)
    except DVRIPAuthError as err:
        raise InvalidAuth from err
    except DVRIPError as err:
        raise CannotConnect from err
    if not info.get("serial"):
        raise CannotConnect
    return info


def _conn_schema(host_field: Any) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_HOST): host_field,
            vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.Coerce(int),
            vol.Required(CONF_USERNAME, default=DEFAULT_USER): str,
            vol.Optional(CONF_PASSWORD, default=""): PASSWORD_SELECTOR,
        }
    )


class KameraConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._found: list[dict[str, Any]] | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> KameraOptionsFlow:
        return KameraOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                info = await _validate(self.hass, user_input)
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(info["serial"])
                self._abort_if_unique_id_configured(
                    updates={CONF_HOST: user_input[CONF_HOST], CONF_HOSTS: info["hosts"]}
                )
                title = (user_input.get(CONF_NAME) or "").strip() or info.get("hostname") or user_input[CONF_HOST]
                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_HOST: user_input[CONF_HOST],
                        CONF_PORT: user_input[CONF_PORT],
                        CONF_USERNAME: user_input[CONF_USERNAME],
                        CONF_PASSWORD: user_input.get(CONF_PASSWORD) or "",
                        CONF_HOSTS: info["hosts"],
                    },
                    options={CONF_STREAM: DEFAULT_STREAM, CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL},
                )

        if self._found is None:
            try:
                self._found = await self.hass.async_add_executor_job(discover, 3.0)
            except OSError as err:
                _LOGGER.debug("Suche nach Kameras fehlgeschlagen: %s", err)
                self._found = []

        configured = {h for e in self._async_current_entries() for h in e.data.get(CONF_HOSTS, [])}
        options = [
            SelectOptionDict(value=d["ip"], label=f"{d['ip']} – {d.get('name') or 'Kamera'}")
            for d in sorted(self._found, key=lambda d: d["ip"])
            if d["ip"] not in configured
        ]
        host_field: Any = (
            SelectSelector(SelectSelectorConfig(options=options, custom_value=True,
                                                mode=SelectSelectorMode.DROPDOWN))
            if options else str
        )
        schema = _conn_schema(host_field).extend({vol.Optional(CONF_NAME): str})
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
            description_placeholders={"found": str(len(options))},
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                info = await _validate(self.hass, user_input)
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(info["serial"])
                self._abort_if_unique_id_mismatch(reason="wrong_camera")
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_HOST: user_input[CONF_HOST],
                        CONF_PORT: user_input[CONF_PORT],
                        CONF_USERNAME: user_input[CONF_USERNAME],
                        CONF_PASSWORD: user_input.get(CONF_PASSWORD) or "",
                        CONF_HOSTS: info["hosts"],
                    },
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(_conn_schema(str), user_input or dict(entry.data)),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, **user_input}
            try:
                await _validate(self.hass, data)
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(entry, data_updates=user_input)
        schema = vol.Schema(
            {
                vol.Required(CONF_USERNAME, default=entry.data[CONF_USERNAME]): str,
                vol.Optional(CONF_PASSWORD, default=""): PASSWORD_SELECTOR,
            }
        )
        return self.async_show_form(step_id="reauth_confirm", data_schema=schema, errors=errors,
                                    description_placeholders={"name": entry.title})


class KameraOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            user_input[CONF_SCAN_INTERVAL] = int(user_input[CONF_SCAN_INTERVAL])
            user_input[CONF_GITLAB_TOKEN] = (user_input.get(CONF_GITLAB_TOKEN) or "").strip()
            user_input.pop(CONF_GITEA_TOKEN, None)
            return self.async_create_entry(data=user_input)
        opts = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(CONF_STREAM, default=opts.get(CONF_STREAM, DEFAULT_STREAM)): SelectSelector(
                    SelectSelectorConfig(options=STREAM_OPTIONS, translation_key="stream",
                                         mode=SelectSelectorMode.LIST)
                ),
                vol.Required(CONF_SCAN_INTERVAL,
                             default=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)): NumberSelector(
                    NumberSelectorConfig(min=10, max=600, step=5, unit_of_measurement="s",
                                         mode=NumberSelectorMode.BOX)
                ),
                vol.Optional(CONF_GITLAB_TOKEN,
                             description={"suggested_value":
                                          opts.get(CONF_GITLAB_TOKEN) or opts.get(CONF_GITEA_TOKEN, "")}
                             ): PASSWORD_SELECTOR,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
