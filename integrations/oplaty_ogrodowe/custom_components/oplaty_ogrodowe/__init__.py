"""The Opłaty Ogrodowe (ROD) integration."""
from __future__ import annotations

import logging
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import OplatyOgrodoweApiClient
from .const import CONF_GARDEN_ID, DOMAIN
from .coordinator import OplatyOgrodoweDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
]

SERVICE_SUBMIT_METER_READING = "podaj_odczyt"

SUBMIT_METER_READING_SCHEMA = vol.Schema(
    {
        vol.Required("rodzaj_licznika"): vol.In(["woda", "prad", "energia"]),
        vol.Required("stan_licznika"): vol.Coerce(float),
        vol.Optional("entry_id"): cv.string,
    }
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Opłaty Ogrodowe from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    session = async_get_clientsession(hass)
    client = OplatyOgrodoweApiClient(session)
    coordinator = OplatyOgrodoweDataUpdateCoordinator(hass, client, entry)

    await coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Register the service if not registered yet
    if not hass.services.has_service(DOMAIN, SERVICE_SUBMIT_METER_READING):

        async def async_handle_submit_meter_reading(call: ServiceCall) -> None:
            """Handle submitting meter reading."""
            meter_type = str(call.data["rodzaj_licznika"]).lower()
            reading = call.data["stan_licznika"]
            entry_id = call.data.get("entry_id")

            if entry_id and entry_id in hass.data[DOMAIN]:
                target_coord = hass.data[DOMAIN][entry_id]
            else:
                coords = list(hass.data[DOMAIN].values())
                if not coords:
                    raise HomeAssistantError("Brak aktywnej integracji Opłaty Ogrodowe")
                target_coord = coords[0]

            meters = target_coord.data.get("meters", [])
            meter_id = None
            for m in meters:
                rodzaj = str(m.get("rodzaj", "")).lower()
                if meter_type in ("prad", "energia") and ("prąd" in rodzaj or "prad" in rodzaj or "energia" in rodzaj):
                    meter_id = m.get("idlicznika")
                    break
                elif meter_type == "woda" and "woda" in rodzaj:
                    meter_id = m.get("idlicznika")
                    break

            if not meter_id:
                raise HomeAssistantError(f"Nie znaleziono licznika dla typu: {meter_type}")

            garden_id = target_coord.entry.data[CONF_GARDEN_ID]
            token = await target_coord._async_ensure_authenticated()

            try:
                res = await target_coord.client.async_submit_meter_reading(
                    garden_id=garden_id,
                    meter_id=str(meter_id),
                    reading_value=reading,
                    session_token=token,
                )
                _LOGGER.info("Odczyt licznika %s wysłany pomyślnie: %s", meter_id, res)
                await target_coord.async_request_refresh()
            except Exception as err:
                raise HomeAssistantError(f"Błąd wysyłania odczytu licznika: {err}") from err

        hass.services.async_register(
            DOMAIN,
            SERVICE_SUBMIT_METER_READING,
            async_handle_submit_meter_reading,
            schema=SUBMIT_METER_READING_SCHEMA,
        )

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        if not hass.data[DOMAIN] and hass.services.has_service(DOMAIN, SERVICE_SUBMIT_METER_READING):
            hass.services.async_remove(DOMAIN, SERVICE_SUBMIT_METER_READING)
    return unload_ok
