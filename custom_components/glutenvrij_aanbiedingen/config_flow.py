from __future__ import annotations

import re
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_BRANDS, CONF_EXCLUDE, CONF_KEYWORDS, CONF_POSTCODE, CONF_RADIUS,
    CONF_SCAN_HOURS, CONF_STORES, DEFAULT_BRANDS, DEFAULT_EXCLUDE, DEFAULT_KEYWORDS,
    DEFAULT_RADIUS_KM, DEFAULT_SCAN_HOURS, DOMAIN, STORE_NAMES,
)

STORES_SEL = selector.SelectSelector(selector.SelectSelectorConfig(
    options=[selector.SelectOptionDict(value=k, label=v + (" (nog niet ondersteund)" if k == "plus" else "")) for k, v in STORE_NAMES.items()],
    multiple=True, mode=selector.SelectSelectorMode.LIST,
))
RADIUS_SEL = selector.NumberSelector(selector.NumberSelectorConfig(
    min=1, max=50, step=1, unit_of_measurement="km", mode=selector.NumberSelectorMode.SLIDER,
))
POSTCODE_RE = r"^\d{4} ?[A-Za-z]{2}$"
HOURS_SEL = selector.NumberSelector(selector.NumberSelectorConfig(
    min=1, max=48, step=1, unit_of_measurement="uur", mode=selector.NumberSelectorMode.BOX,
))
TEXT_SEL = selector.TextSelector(selector.TextSelectorConfig(multiline=True))


def _base_schema(cur: dict) -> dict:
    return {
        vol.Required(CONF_STORES, default=cur.get(CONF_STORES, [k for k in STORE_NAMES if k != "plus"])): STORES_SEL,
        vol.Required(CONF_SCAN_HOURS, default=cur.get(CONF_SCAN_HOURS, DEFAULT_SCAN_HOURS)): HOURS_SEL,
    }


def _location_schema() -> dict:
    return {
        vol.Optional(CONF_POSTCODE): str,
        vol.Required(CONF_RADIUS, default=DEFAULT_RADIUS_KM): RADIUS_SEL,
    }


class GlutenvrijConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            pc = user_input.get(CONF_POSTCODE, "").strip()
            if pc and not re.match(POSTCODE_RE, pc):
                errors[CONF_POSTCODE] = "invalid_postcode"
            else:
                user_input[CONF_POSTCODE] = pc.upper().replace(" ", "")
                return self.async_create_entry(title="Glutenvrije aanbiedingen", data=user_input)
        schema = vol.Schema({**_location_schema(), **_base_schema({})})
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
        schema = {
            **_base_schema(cur),
            vol.Optional(CONF_BRANDS, default=_txt(cur.get(CONF_BRANDS, DEFAULT_BRANDS))): TEXT_SEL,
            vol.Optional(CONF_KEYWORDS, default=_txt(cur.get(CONF_KEYWORDS, DEFAULT_KEYWORDS))): TEXT_SEL,
            vol.Optional(CONF_EXCLUDE, default=_txt(cur.get(CONF_EXCLUDE, DEFAULT_EXCLUDE))): TEXT_SEL,
        }
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema))


def _txt(v) -> str:
    return "\n".join(v) if isinstance(v, list) else (v or "")
