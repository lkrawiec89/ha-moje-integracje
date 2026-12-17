"""Config flow for Opłaty Ogrodowe (ROD) integration."""
from __future__ import annotations

import logging
from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    OplatyOgrodoweApiClient,
    OplatyOgrodoweAuthError,
    OplatyOgrodoweApiError,
)
from .const import (
    CONF_CITY,
    CONF_EMAIL,
    CONF_GARDEN_ID,
    CONF_GARDEN_NAME,
    CONF_PASSWORD,
    CONF_PLOT_ID,
    CONF_PLOT_NUMBER,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class OplatyOgrodoweConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Opłaty Ogrodowe."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize flow."""
        self._gardens_data: list[dict[str, Any]] = []
        self._selected_city: str | None = None
        self._selected_garden_id: str | None = None
        self._selected_garden_name: str | None = None
        self._plots_data: list[dict[str, Any]] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 1: Select City and ROD Garden."""
        errors: dict[str, str] = {}
        session = async_get_clientsession(self.hass)
        client = OplatyOgrodoweApiClient(session)

        if not self._gardens_data:
            try:
                self._gardens_data = await client.async_get_gardens()
            except OplatyOgrodoweApiError:
                errors["base"] = "cannot_connect"

        # Build garden choices: "City - Garden Name" -> garden_id
        garden_options: dict[str, str] = {}
        garden_names_map: dict[str, str] = {}
        garden_city_map: dict[str, str] = {}

        for item in self._gardens_data:
            city = item.get("miasto", "")
            for g in item.get("ogrody", []):
                gid = g.get("id", "")
                gname = g.get("nazwa", gid)
                display_label = f"{city}: {gname}"
                garden_options[gid] = display_label
                garden_names_map[gid] = gname
                garden_city_map[gid] = city

        if user_input is not None:
            self._selected_garden_id = user_input[CONF_GARDEN_ID]
            self._selected_garden_name = garden_names_map.get(
                self._selected_garden_id, self._selected_garden_id
            )
            self._selected_city = garden_city_map.get(self._selected_garden_id, "")
            return await self.async_step_plot()

        schema = vol.Schema(
            {
                vol.Required(CONF_GARDEN_ID): vol.In(garden_options)
                if garden_options
                else str,
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_plot(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 2: Select Plot and enter Password/PIN."""
        errors: dict[str, str] = {}
        session = async_get_clientsession(self.hass)
        client = OplatyOgrodoweApiClient(session)

        if not self._plots_data and self._selected_garden_id:
            try:
                self._plots_data = await client.async_get_plots(self._selected_garden_id)
            except OplatyOgrodoweApiError:
                errors["base"] = "cannot_connect"

        plot_options: dict[str, str] = {}
        plot_numbers_map: dict[str, str] = {}
        for p in self._plots_data:
            pid = str(p.get("iddzialki", ""))
            pnum = str(p.get("numerdzialki", pid))
            plot_options[pid] = f"Działka nr {pnum}"
            plot_numbers_map[pid] = pnum

        if user_input is not None:
            plot_id = user_input[CONF_PLOT_ID]
            password = user_input[CONF_PASSWORD]
            email = user_input.get(CONF_EMAIL, "")
            plot_number = plot_numbers_map.get(plot_id, plot_id)

            # Validate credentials against the API
            try:
                login_res = await client.async_login(
                    garden_id=self._selected_garden_id,
                    plot_id=plot_id,
                    password=password,
                    email=email,
                )
                if "plot_number" in login_res and login_res["plot_number"]:
                    plot_number = login_res["plot_number"]
            except OplatyOgrodoweAuthError as err:
                err_msg = str(err).lower()
                if "zablokowane" in err_msg or "prób" in err_msg:
                    errors["base"] = "blocked"
                elif "hasło" in err_msg:
                    errors["base"] = "invalid_password"
                elif "pin" in err_msg:
                    errors["base"] = "invalid_pin"
                else:
                    errors["base"] = "invalid_auth"
            except OplatyOgrodoweApiError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error during authentication")
                errors["base"] = "unknown"

            if not errors:
                unique_id = f"{self._selected_garden_id}_{plot_id}"
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                title = f"Działka {plot_number} ({self._selected_garden_name})"
                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_CITY: self._selected_city,
                        CONF_GARDEN_ID: self._selected_garden_id,
                        CONF_GARDEN_NAME: self._selected_garden_name,
                        CONF_PLOT_ID: plot_id,
                        CONF_PLOT_NUMBER: plot_number,
                        CONF_PASSWORD: password,
                        CONF_EMAIL: email,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_PLOT_ID): vol.In(plot_options)
                if plot_options
                else str,
                vol.Required(CONF_PASSWORD): str,
                vol.Optional(CONF_EMAIL, default=""): str,
            }
        )

        return self.async_show_form(
            step_id="plot",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "garden": self._selected_garden_name or "",
            },
        )
