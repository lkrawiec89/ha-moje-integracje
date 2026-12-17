"""Czujnik meczu ZAKSY (sensor.zaksa_mecz)."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ZaksaCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([ZaksaMatchSensor(entry.runtime_data)])


class ZaksaMatchSensor(CoordinatorEntity[ZaksaCoordinator], SensorEntity):
    _attr_has_entity_name = False
    _attr_name = "ZAKSA mecz"
    _attr_icon = "mdi:volleyball"
    _attr_unique_id = "zaksa_mecz"
    # Duże, często zmieniane atrybuty nie trafiają do bazy rekorderu.
    _unrecorded_attributes = frozenset({"tabela_liga", "kolejne_mecze", "ostatnie_wyniki", "tabela"})
    _attr_device_info = DeviceInfo(identifiers={(DOMAIN, "zaksa")}, name="ZAKSA Kędzierzyn-Koźle",
                                   manufacturer="PlusLiga")

    @property
    def native_value(self) -> str:
        return self.coordinator.data["state"]

    @property
    def extra_state_attributes(self) -> dict:
        return self.coordinator.data["attrs"]
