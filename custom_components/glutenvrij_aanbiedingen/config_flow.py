from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_POSTCODE_ENTITY, CONF_RADIUS_ENTITY, CONF_SCAN_MINUTES, CONF_TOKEN, CONF_URL,
    DEFAULT_SCAN_MINUTES, DOMAIN,
)

HELPERS = {
    vol.Optional(CONF_POSTCODE_ENTITY): selector.EntitySelector(
        selector.EntitySelectorConfig(domain=["input_text", "sensor"])
    ),
    vol.Optional(CONF_RADIUS_ENTITY): selector.EntitySelector(
        selector.EntitySelectorConfig(domain=["input_number", "sensor"])
    ),
}


class GlutenvrijConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            url = user_input[CONF_URL].rstrip("/")
            try:
                session = async_get_clientsession(self.hass)
                async with session.get(f"{url}/api/status", timeout=10) as r:
                    r.raise_for_status()
            except Exception:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(url)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="Glutenvrije aanbiedingen", data={**user_input, CONF_URL: url})

        schema = vol.Schema({
            vol.Required(CONF_URL, default="http://glutenvrij:8080"): str,
            vol.Optional(CONF_TOKEN): str,
            **HELPERS,
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(entry: ConfigEntry) -> OptionsFlow:
        return GlutenvrijOptionsFlow()


class GlutenvrijOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        cur = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema({
            vol.Optional(CONF_POSTCODE_ENTITY, description={"suggested_value": cur.get(CONF_POSTCODE_ENTITY)}):
                HELPERS[vol.Optional(CONF_POSTCODE_ENTITY)],
            vol.Optional(CONF_RADIUS_ENTITY, description={"suggested_value": cur.get(CONF_RADIUS_ENTITY)}):
                HELPERS[vol.Optional(CONF_RADIUS_ENTITY)],
            vol.Required(CONF_SCAN_MINUTES, default=cur.get(CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES)):
                vol.All(vol.Coerce(int), vol.Range(min=5, max=1440)),
        })
        return self.async_show_form(step_id="init", data_schema=schema)
