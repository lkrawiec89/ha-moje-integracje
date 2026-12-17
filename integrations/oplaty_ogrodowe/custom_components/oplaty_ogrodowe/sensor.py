"""Sensors for Opłaty Ogrodowe (ROD)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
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
    """Set up Opłaty Ogrodowe sensor entities."""
    coordinator: OplatyOgrodoweDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[SensorEntity] = [
        OplatyOgrodoweAmountRemainingSensor(coordinator, entry),
        OplatyOgrodoweAmountPaidSensor(coordinator, entry),
        OplatyOgrodoweTotalBilledSensor(coordinator, entry),
        OplatyOgrodoweWaterMeterSensor(coordinator, entry),
        OplatyOgrodoweElectricityMeterSensor(coordinator, entry),
        OplatyOgrodoweCommunityWorkSensor(coordinator, entry),
        OplatyOgrodoweLatestAnnouncementSensor(coordinator, entry),
        OplatyOgrodoweBankAccountSensor(coordinator, entry),
        OplatyOgrodowePlotAreaSensor(coordinator, entry),
        OplatyOgrodoweGardenerDataSensor(coordinator, entry),
    ]

    async_add_entities(entities)


class OplatyOgrodoweBaseSensor(CoordinatorEntity[OplatyOgrodoweDataUpdateCoordinator], SensorEntity):
    """Base sensor for Opłaty Ogrodowe."""

    def __init__(
        self,
        coordinator: OplatyOgrodoweDataUpdateCoordinator,
        entry: ConfigEntry,
        entity_key: str,
        name: str,
    ) -> None:
        """Initialize the base sensor."""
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


class OplatyOgrodoweAmountRemainingSensor(OplatyOgrodoweBaseSensor):
    """Sensor showing remaining amount to pay."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "PLN"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:cash-clock"

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "remaining_amount", "Pozostało do zapłaty")

    @property
    def native_value(self) -> float:
        payments = self.coordinator.data.get("payments", {})
        try:
            val = payments.get("doZaplaty")
            if val is None:
                val = payments.get("razemPozostalo")
            if val is None:
                val = payments.get("kwotaPozostala", 0)
            return float(str(val).replace(",", "."))
        except (ValueError, TypeError):
            return 0.0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        payments = self.coordinator.data.get("payments", {})
        return {
            "pozycje": payments.get("pozycje", []),
            "pozostala_zaleglosc": payments.get("pozostalaZaleglosc", "0.00"),
            "pozostalo_prad": payments.get("pozostaloPrad", 0.0),
            "pozostalo_ogrod": payments.get("pozostaloOgrod", 0.0),
            "wszystko_oplacone": payments.get("wszystkoOplacone", True),
        }


class OplatyOgrodoweAmountPaidSensor(OplatyOgrodoweBaseSensor):
    """Sensor showing total amount paid."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "PLN"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:cash-check"

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "paid_amount", "Kwota zapłacona")

    @property
    def native_value(self) -> float:
        payments = self.coordinator.data.get("payments", {})
        try:
            val = payments.get("razemZaplacone")
            if val is None:
                val = payments.get("kwotaZaplacona", 0)
            return float(str(val).replace(",", "."))
        except (ValueError, TypeError):
            return 0.0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        payments = self.coordinator.data.get("payments", {})
        history = payments.get("historiaNaliczen", [])
        return {
            "liczba_naliczen": len(history),
            "historia_naliczen": history,
            "naliczenia": payments.get("naliczenia", []),
            "nadplaty": payments.get("nadplaty", []),
            "suma_nadplat": payments.get("sumaNadplat", 0.0),
        }


class OplatyOgrodoweTotalBilledSensor(OplatyOgrodoweBaseSensor):
    """Sensor showing total billed amount."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "PLN"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_icon = "mdi:receipt"

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "total_billed", "Naliczenia razem")

    @property
    def native_value(self) -> float:
        payments = self.coordinator.data.get("payments", {})
        try:
            val = payments.get("razemNaliczone")
            if val is None:
                val = payments.get("kwota", 0)
            return float(str(val).replace(",", "."))
        except (ValueError, TypeError):
            return 0.0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        payments = self.coordinator.data.get("payments", {})
        return {
            "do_zaplaty": payments.get("doZaplaty", 0.0),
            "razem_pozostalo": payments.get("razemPozostalo", 0.0),
            "wszystko_oplacone": payments.get("wszystkoOplacone", True),
        }


class OplatyOgrodoweWaterMeterSensor(OplatyOgrodoweBaseSensor):
    """Sensor showing water meter state."""

    _attr_device_class = SensorDeviceClass.WATER
    _attr_native_unit_of_measurement = "m³"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_icon = "mdi:water"

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "water_meter", "Licznik wody")

    def _get_water_data(self) -> dict[str, Any] | None:
        meters = self.coordinator.data.get("meters", [])
        for m in meters:
            if "woda" in str(m.get("rodzaj", "")).lower():
                return m
        return None

    def _get_all_water_readings(self) -> list[dict[str, Any]]:
        meters = self.coordinator.data.get("meters", [])
        return [m for m in meters if "woda" in str(m.get("rodzaj", "")).lower()]

    @property
    def native_value(self) -> float | None:
        woda = self._get_water_data()
        if woda:
            try:
                return float(str(woda.get("stanLicznika", 0)).replace(",", "."))
            except (ValueError, TypeError):
                pass
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        woda = self._get_water_data()
        all_water = self._get_all_water_readings()
        if woda:
            return {
                "id_licznika": woda.get("idlicznika"),
                "numer_licznika": woda.get("numerLicznika"),
                "data_odczytu": woda.get("dataOdczytu"),
                "ostatnie_zuzycie": woda.get("zuzycie"),
                "jednostka": woda.get("jednostka", "m³"),
                "moze_wprowadzac": woda.get("mozeWprowadzac", False),
                "historia_odczytow": [
                    {
                        "data": m.get("dataOdczytu"),
                        "stan": m.get("stanLicznika"),
                        "zuzycie": m.get("zuzycie"),
                        "jednostka": m.get("jednostka", "m³"),
                    }
                    for m in all_water
                ],
            }
        return {}


class OplatyOgrodoweElectricityMeterSensor(OplatyOgrodoweBaseSensor):
    """Sensor showing electricity meter state."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = "kWh"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_icon = "mdi:lightning-bolt"

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "electricity_meter", "Licznik energii elektrycznej")

    def _get_elec_data(self) -> dict[str, Any] | None:
        meters = self.coordinator.data.get("meters", [])
        for m in meters:
            rodzaj = str(m.get("rodzaj", "")).lower()
            if "prąd" in rodzaj or "prad" in rodzaj or "energia" in rodzaj:
                return m
        return None

    def _get_all_elec_readings(self) -> list[dict[str, Any]]:
        meters = self.coordinator.data.get("meters", [])
        return [
            m for m in meters
            if any(k in str(m.get("rodzaj", "")).lower() for k in ("prąd", "prad", "energia"))
        ]

    @property
    def native_value(self) -> float | None:
        elec = self._get_elec_data()
        if elec:
            try:
                return float(str(elec.get("stanLicznika", 0)).replace(",", "."))
            except (ValueError, TypeError):
                pass
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        elec = self._get_elec_data()
        all_elec = self._get_all_elec_readings()
        if elec:
            return {
                "id_licznika": elec.get("idlicznika"),
                "numer_licznika": elec.get("numerLicznika"),
                "data_odczytu": elec.get("dataOdczytu"),
                "ostatnie_zuzycie": elec.get("zuzycie"),
                "jednostka": elec.get("jednostka", "kWh"),
                "moze_wprowadzac": elec.get("mozeWprowadzac", False),
                "historia_odczytow": [
                    {
                        "data": m.get("dataOdczytu"),
                        "stan": m.get("stanLicznika"),
                        "zuzycie": m.get("zuzycie"),
                        "jednostka": m.get("jednostka", "kWh"),
                    }
                    for m in all_elec
                ],
            }
        return {}


class OplatyOgrodoweCommunityWorkSensor(OplatyOgrodoweBaseSensor):
    """Sensor for community work hours (prace społeczne)."""

    _attr_native_unit_of_measurement = "h"
    _attr_icon = "mdi:handshake"

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "community_work", "Prace społeczne (godziny)")

    @property
    def native_value(self) -> float | int:
        cw = self.coordinator.data.get("community_work", {})
        try:
            val = cw.get("przepracowano") or cw.get("godziny", 0)
            return float(str(val).replace(",", "."))
        except (ValueError, TypeError):
            return 0


class OplatyOgrodoweLatestAnnouncementSensor(OplatyOgrodoweBaseSensor):
    """Sensor displaying the latest announcement from ROD management."""

    _attr_icon = "mdi:bullhorn"

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "latest_announcement", "Ostatni komunikat zarządu")

    @property
    def native_value(self) -> str:
        ann = self.coordinator.data.get("announcements", [])
        if ann and isinstance(ann, list) and len(ann) > 0:
            return ann[0].get("tytul", "Brak komunikatów")
        return "Brak komunikatów"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        ann = self.coordinator.data.get("announcements", [])
        if ann and isinstance(ann, list) and len(ann) > 0:
            first = ann[0]
            return {
                "data_publikacji": first.get("datapub"),
                "tresc": first.get("tresc"),
                "wszystkie_komunikaty_liczba": len(ann),
                "wszystkie_komunikaty": [
                    {
                        "id": item.get("id"),
                        "tytul": item.get("tytul"),
                        "tresc": item.get("tresc"),
                        "data": item.get("datapub"),
                    }
                    for item in ann
                ],
            }
        return {}


class OplatyOgrodoweBankAccountSensor(OplatyOgrodoweBaseSensor):
    """Sensor providing bank account details for wire transfers."""

    _attr_icon = "mdi:bank"

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "bank_account", "Konto bankowe do wpłat")

    @property
    def native_value(self) -> str:
        gd = self.coordinator.data.get("garden_details", {})
        return gd.get("NRKONTA", "Brak danych")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        gd = self.coordinator.data.get("garden_details", {})
        plot_number = self._entry.data.get(CONF_PLOT_NUMBER, "")
        garden_name = self._entry.data.get(CONF_GARDEN_NAME, "")
        return {
            "nazwa_ogrodu": gd.get("NAZWAOGRODU", garden_name),
            "telefon": gd.get("TELEFON"),
            "email": gd.get("EMAIL"),
            "adres": f"{gd.get('ULICALOK', '')}, {gd.get('KODMIASTALOK', '')}".strip(", "),
            "sugerowany_tytul_przelewu": f"Opłata ogrodowa - Działka {plot_number}",
        }


class OplatyOgrodowePlotAreaSensor(OplatyOgrodoweBaseSensor):
    """Sensor showing plot area in square meters."""

    _attr_native_unit_of_measurement = "m²"
    _attr_icon = "mdi:texture-box"

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "plot_area", "Powierzchnia działki")

    @property
    def native_value(self) -> float | None:
        pd = self.coordinator.data.get("plot_details", {})
        try:
            area = pd.get("POWIERZCHNIA")
            if area:
                return float(str(area).replace(",", "."))
        except (ValueError, TypeError):
            pass
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        pd = self.coordinator.data.get("plot_details", {})
        return {
            "wlasciciel": pd.get("NAZWAKONTR_WLA"),
            "malzonek": pd.get("NAZWAKONTR_MALZ"),
            "data_nabycia": pd.get("DATAOD"),
            "dokument_nabycia": pd.get("DOKUMENTNABYCIA"),
        }


class OplatyOgrodoweGardenerDataSensor(OplatyOgrodoweBaseSensor):
    """Sensor displaying gardener contact and membership details."""

    _attr_icon = "mdi:account-details"

    def __init__(self, coordinator: OplatyOgrodoweDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "gardener_details", "Dane działkowca")

    @property
    def native_value(self) -> str:
        ud = self.coordinator.data.get("user_details", {})
        pd = self.coordinator.data.get("plot_details", {})
        return ud.get("dzialkowiec") or pd.get("NAZWAKONTR_WLA") or "Działkowiec"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        ud = self.coordinator.data.get("user_details", {})
        pd = self.coordinator.data.get("plot_details", {})
        return {
            "wlasciciel": ud.get("dzialkowiec") or pd.get("NAZWAKONTR_WLA"),
            "malzonek": ud.get("malzonek") or pd.get("NAZWAKONTR_MALZ"),
            "adres": f"{ud.get('adres', '')}, {ud.get('kod_pocztowy', '')} {ud.get('miasto', '')}".strip(", "),
            "telefon": ud.get("telefon", "Brak"),
            "email": ud.get("email", "Brak"),
            "telefon_malzonka": ud.get("telefon_malzonka") or "Brak",
            "email_malzonka": ud.get("email_malzonka") or "Brak",
            "numer_dzialki": ud.get("numer_dzialki") or self._entry.data.get(CONF_PLOT_NUMBER, ""),
            "powierzchnia": ud.get("powierzchnia") or pd.get("POWIERZCHNIA"),
        }

