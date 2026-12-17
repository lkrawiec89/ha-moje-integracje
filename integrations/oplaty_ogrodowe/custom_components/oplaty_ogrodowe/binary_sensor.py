"""Binary sensors for Opłaty Ogrodowe (ROD)."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_GARDEN_ID,
    CONF_GARDEN_NAME,
    CONF_PLOT_ID,
    CONF_PLOT_NUMBER,
    DOMAIN,
)
from .coordinator import OplatyOgrodoweDataUpdateCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Opłaty Ogrodowe binary sensors."""
    coordinator: OplatyOgrodoweDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[BinarySensorEntity] = [
        OplatyOgrodoweOverdueBinarySensor(coordinator, entry),
        OplatyOgrodoweUnreadAnnouncementsBinarySensor(coordinator, entry),
    ]

    async_add_entities(entities)


class OplatyOgrodoweBaseBinarySensor(CoordinatorEntity[OplatyOgrodoweDataUpdateCoordinator], BinarySensorEntity):
    """Base binary sensor for Opłaty Ogrodowe."""

    def __init__(
        self,
        coordinator: OplatyOgrodoweDataUpdateCoordinator,
        entry: ConfigEntry,
        entity_key: str,
        name: str,
    ) -> None:
        """Initialize binary sensor."""
        super().__init__(coordinator)
        self._entry = entry
        self._entity_key = entity_key
        self._attr_name = name

        garden_id = entry.data[CONF_GARDEN_ID]
        garden_name = entry.data.get(CONF_GARDEN_NAME, garden_id)
        plot_id = entry.data[CONF_PLOT_ID]
        plot_number = entry.data.get(CONF_PLOT_NUMBER, plot_id)

        self._attr_unique_id = f"{garden_id}_{plot_id}_{entity_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{garden_id}_{plot_id}")},
            name=f"ROD {garden_name} - Działka {plot_number}",
            manufacturer="oplatyogrodowe.pl",
            model="Działka Ogrodowa ROD",
        )


class OplatyOgrodoweOverdueBinarySensor(OplatyOgrodoweBaseBinarySensor):
    """Binary sensor indicating if there are overdue payments."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "is_overdue", "Zaległość w opłatach")

    @property
    def is_on(self) -> bool:
        """Return true if remaining amount is greater than zero."""
        payments = self.coordinator.data.get("payments", {})
        try:
            val = payments.get("kwotaPozostala", 0)
            return float(str(val).replace(",", ".")) > 0
        except (ValueError, TypeError):
            return False


class OplatyOgrodoweUnreadAnnouncementsBinarySensor(OplatyOgrodoweBaseBinarySensor):
    """Binary sensor indicating if announcements exist."""

    _attr_icon = "mdi:bell-alert"

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "has_announcements", "Komunikaty od zarządu")

    @property
    def is_on(self) -> bool:
        """Return true if there are announcements."""
        ann = self.coordinator.data.get("announcements", [])
        return bool(ann and len(ann) > 0)
