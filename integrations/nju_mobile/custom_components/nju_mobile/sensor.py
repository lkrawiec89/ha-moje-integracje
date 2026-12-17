"""Sensory nju mobile."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfInformation
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import NjuCoordinator


@dataclass(frozen=True, kw_only=True)
class NjuSensorDescription(SensorEntityDescription):
    key: str


GB = UnitOfInformation.GIGABYTES
SENSORS: tuple[NjuSensorDescription, ...] = (
    NjuSensorDescription(key="data_left_gb", translation_key="data_left", native_unit_of_measurement=GB,
                         device_class=SensorDeviceClass.DATA_SIZE, state_class=SensorStateClass.MEASUREMENT,
                         suggested_display_precision=1, icon="mdi:signal-4g"),
    NjuSensorDescription(key="data_used_gb", translation_key="data_used", native_unit_of_measurement=GB,
                         device_class=SensorDeviceClass.DATA_SIZE, state_class=SensorStateClass.MEASUREMENT,
                         suggested_display_precision=1),
    NjuSensorDescription(key="data_total_gb", translation_key="data_total", native_unit_of_measurement=GB,
                         device_class=SensorDeviceClass.DATA_SIZE, suggested_display_precision=0),
    NjuSensorDescription(key="data_used_percent", translation_key="data_used_percent",
                         native_unit_of_measurement=PERCENTAGE, state_class=SensorStateClass.MEASUREMENT,
                         suggested_display_precision=1, icon="mdi:percent"),
    NjuSensorDescription(key="renewal", translation_key="renewal", device_class=SensorDeviceClass.TIMESTAMP),
    NjuSensorDescription(key="monthly_fee", translation_key="monthly_fee", native_unit_of_measurement="PLN",
                         device_class=SensorDeviceClass.MONETARY, suggested_display_precision=2),
    NjuSensorDescription(key="tenure_months", translation_key="tenure_months", icon="mdi:calendar-clock",
                         native_unit_of_measurement="mies."),
)


ACCOUNT_SENSORS: tuple[NjuSensorDescription, ...] = (
    NjuSensorDescription(key="unpaid_count", translation_key="unpaid_count", icon="mdi:file-alert"),
    NjuSensorDescription(key="unpaid_amount", translation_key="unpaid_amount", native_unit_of_measurement="PLN",
                         device_class=SensorDeviceClass.MONETARY, suggested_display_precision=2),
    NjuSensorDescription(key="next_charge_amount", translation_key="next_charge_amount",
                         native_unit_of_measurement="PLN", device_class=SensorDeviceClass.MONETARY,
                         suggested_display_precision=2),
    NjuSensorDescription(key="next_charge_date", translation_key="next_charge_date",
                         device_class=SensorDeviceClass.TIMESTAMP),
    NjuSensorDescription(key="wallet_shortfall", translation_key="wallet_shortfall",
                         native_unit_of_measurement="PLN", device_class=SensorDeviceClass.MONETARY,
                         suggested_display_precision=2, icon="mdi:wallet-plus"),
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    coordinator: NjuCoordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        NjuSensor(coordinator, entry, msisdn, d)
        for msisdn, values in coordinator.data.items() if msisdn != "account"
        for d in SENSORS if d.key in values
    ]
    account = coordinator.data["account"]
    if account.get("wallet") is not None:
        entities.append(NjuWallet(coordinator, entry))
    entities.extend(
        NjuAccountSensor(coordinator, entry, d) for d in ACCOUNT_SENSORS if account.get(d.key) is not None
    )
    async_add_entities(entities)


class NjuSensor(CoordinatorEntity[NjuCoordinator], SensorEntity):
    _attr_has_entity_name = True
    entity_description: NjuSensorDescription

    def __init__(self, coordinator: NjuCoordinator, entry: ConfigEntry, msisdn: str, description: NjuSensorDescription) -> None:
        super().__init__(coordinator)
        self.msisdn = msisdn
        self.entity_description = description
        self._attr_unique_id = f"{msisdn}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, msisdn)}, name=f"nju …{msisdn[-3:]}", manufacturer="nju (nieoficjalnie)",
            model=coordinator.data[msisdn].get("plan"), entry_type=DeviceEntryType.SERVICE,
            serial_number=msisdn,
        )

    @property
    def native_value(self) -> Any:
        return (self.coordinator.data.get(self.msisdn) or {}).get(self.entity_description.key)


class NjuWallet(CoordinatorEntity[NjuCoordinator], SensorEntity):
    """Portfel cyfrowy konta (wspólny dla wszystkich numerów)."""

    _attr_has_entity_name = True
    _attr_translation_key = "wallet"
    _attr_native_unit_of_measurement = "PLN"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:wallet"

    def __init__(self, coordinator: NjuCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.unique_id}_wallet"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)}, name="nju konto", manufacturer="nju (nieoficjalnie)",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> Any:
        return self.coordinator.data["account"].get("wallet")


class NjuAccountSensor(CoordinatorEntity[NjuCoordinator], SensorEntity):
    """Dane całego konta: faktury i najbliższa opłata."""

    _attr_has_entity_name = True
    entity_description: NjuSensorDescription

    def __init__(self, coordinator: NjuCoordinator, entry: ConfigEntry, description: NjuSensorDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.unique_id}_{description.key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.unique_id)}, name="nju konto",
                                            manufacturer="nju (nieoficjalnie)", entry_type=DeviceEntryType.SERVICE)

    @property
    def native_value(self) -> Any:
        return self.coordinator.data["account"].get(self.entity_description.key)
