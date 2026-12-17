"""DataUpdateCoordinator for Opłaty Ogrodowe (ROD)."""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import (
    OplatyOgrodoweApiClient,
    OplatyOgrodoweAuthError,
    OplatyOgrodoweApiError,
)
from .const import (
    CONF_EMAIL,
    CONF_GARDEN_ID,
    CONF_PASSWORD,
    CONF_PLOT_ID,
    CONF_PLOT_NUMBER,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class OplatyOgrodoweDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Class to manage fetching Opłaty Ogrodowe data from the API."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: OplatyOgrodoweApiClient,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.data[CONF_GARDEN_ID]}_{entry.data[CONF_PLOT_ID]}",
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.client = client
        self.entry = entry
        self.session_token: str | None = None
        self.plot_holder_id: str = "1"
        self.garden_details: dict[str, Any] = {}
        self.user_details: dict[str, Any] = {}

    async def _async_ensure_authenticated(self) -> str:
        """Ensure an active session token is available, logging in if needed."""
        if self.session_token:
            return self.session_token

        data = self.entry.data
        login_res = await self.client.async_login(
            garden_id=data[CONF_GARDEN_ID],
            plot_id=data[CONF_PLOT_ID],
            password=data[CONF_PASSWORD],
            email=data.get(CONF_EMAIL, ""),
        )
        self.session_token = login_res["token"]
        self.plot_holder_id = login_res.get("plot_holder_id", "1")
        self.user_details = login_res.get("user_details", {})
        return self.session_token

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch latest data from Opłaty Ogrodowe."""
        data = self.entry.data
        garden_id = data[CONF_GARDEN_ID]
        plot_id = data[CONF_PLOT_ID]
        plot_number = data.get(CONF_PLOT_NUMBER, plot_id)

        try:
            token = await self._async_ensure_authenticated()
        except OplatyOgrodoweAuthError as err:
            raise UpdateFailed(f"Authentication failed: {err}") from err
        except OplatyOgrodoweApiError as err:
            raise UpdateFailed(f"API connection error: {err}") from err

        # Load garden details if not loaded yet
        if not self.garden_details:
            self.garden_details = await self.client.async_get_garden_details(garden_id)

        async def _fetch_all(current_token: str) -> dict[str, Any]:
            plot_details = await self.client.async_get_plot_details(garden_id, plot_id, current_token)
            payments = await self.client.async_get_payments(
                garden_id, plot_id, plot_number, self.plot_holder_id, current_token
            )
            meters = await self.client.async_get_meter_readings(garden_id, plot_id, current_token)
            announcements = await self.client.async_get_announcements(garden_id, current_token)
            community_work = await self.client.async_get_community_work(garden_id, plot_id, current_token)

            return {
                "garden_details": self.garden_details,
                "plot_details": plot_details,
                "payments": payments,
                "meters": meters,
                "announcements": announcements,
                "community_work": community_work,
                "user_details": self.user_details,
            }

        try:
            return await _fetch_all(token)
        except OplatyOgrodoweAuthError:
            # Session expired, clear token and retry once
            _LOGGER.debug("Session expired. Re-authenticating...")
            self.session_token = None
            try:
                new_token = await self._async_ensure_authenticated()
                return await _fetch_all(new_token)
            except Exception as err:
                raise UpdateFailed(f"Failed to re-authenticate: {err}") from err
        except Exception as err:
            raise UpdateFailed(f"Unexpected error updating data: {err}") from err
