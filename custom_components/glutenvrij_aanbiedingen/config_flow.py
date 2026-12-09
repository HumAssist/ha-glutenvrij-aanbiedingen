from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_BRANDS, CONF_EXCLUDE, CONF_KEYWORDS, CONF_POSTCODE_ENTITY, CONF_RADIUS_ENTITY,
    CONF_SCAN_HOURS, CONF_STORES, DEFAULT_BRANDS, DEFAULT_EXCLUDE, DEFAULT_KEYWORDS,
    DEFAULT_SCAN_HOURS, DOMAIN, STORE_NAMES,
)

STORES_SEL = selector.SelectSelector(selector.SelectSelectorConfig(
    options=[selector.SelectOptionDict(value=k, label=v) for k, v in STORE_NAMES.items()],
    multiple=True, mode=selector.SelectSelectorMode.LIST,
))
POSTCODE_SEL = selector.EntitySelector(selector.EntitySelectorConfig(domain=["input_text", "sensor"]))
RADIUS_SEL = selector.EntitySelector(selector.EntitySelectorConfig(domain=["input_number", "sensor"]))
HOURS_SEL = selector.NumberSelector(selector.NumberSelectorConfig(
    min=1, max=48, step=1, unit_of_measurement="uur", mode=selector.NumberSelectorMode.BOX,
))
TEXT_SEL = selector.TextSelector(selector.TextSelectorConfig(multiline=True))


def _base_schema(cur: dict) -> dict:
    def sv(key, default=None):
        return {"suggested_value": cur.get(key, default)}
    return {
        vol.Required(CONF_STORES, default=cur.get(CONF_STORES, list(STORE_NAMES))): STORES_SEL,
        vol.Optional(CONF_POSTCODE_ENTITY, description=sv(CONF_POSTCODE_ENTITY)): POSTCODE_SEL,
        vol.Optional(CONF_RADIUS_ENTITY, description=sv(CONF_RADIUS_ENTITY)): RADIUS_SEL,
        vol.Required(CONF_SCAN_HOURS, default=cur.get(CONF_SCAN_HOURS, DEFAULT_SCAN_HOURS)): HOURS_SEL,
    }


class GlutenvrijConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="Glutenvrije aanbiedingen", data=user_input)
        return self.async_show_form(step_id="user", data_schema=vol.Schema(_base_schema({})))

    @staticmethod
    @callback
    def async_get_options_flow(entry: ConfigEntry) -> OptionsFlow:
        return GlutenvrijOptionsFlow()


class GlutenvrijOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        cur = {**self.config_entry.data, **self.config_entry.options}
        schema = {
            **_base_schema(cur),
            vol.Optional(CONF_BRANDS, default=_txt(cur.get(CONF_BRANDS, DEFAULT_BRANDS))): TEXT_SEL,
            vol.Optional(CONF_KEYWORDS, default=_txt(cur.get(CONF_KEYWORDS, DEFAULT_KEYWORDS))): TEXT_SEL,
            vol.Optional(CONF_EXCLUDE, default=_txt(cur.get(CONF_EXCLUDE, DEFAULT_EXCLUDE))): TEXT_SEL,
        }
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema))


def _txt(v) -> str:
    return "\n".join(v) if isinstance(v, list) else (v or "")
