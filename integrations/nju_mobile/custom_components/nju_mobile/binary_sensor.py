"""Ostrzeżenie o płatności nju."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import NjuCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities([NjuPaymentProblem(entry.runtime_data, entry)])


class NjuPaymentProblem(CoordinatorEntity[NjuCoordinator], BinarySensorEntity):
    """Włączony, gdy są nieopłacone faktury albo portfel nie pokryje najbliższej opłaty (≤ 7 dni)."""

    _attr_has_entity_name = True
    _attr_translation_key = "payment_problem"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: NjuCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id}_payment_problem"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.unique_id)}, name="nju konto",
                                            manufacturer="nju (nieoficjalnie)", entry_type=DeviceEntryType.SERVICE)

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data["account"].get("payment_problem"))

    @property
    def extra_state_attributes(self) -> dict:
        a = self.coordinator.data["account"]
        return {k: a.get(k) for k in ("unpaid_count", "unpaid_amount", "wallet_shortfall", "next_charge_amount")}
