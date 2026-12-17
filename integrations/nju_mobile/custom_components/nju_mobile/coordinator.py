"""Koordynator danych nju mobile."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import NjuApi, NjuApiError, NjuAuthError
from .const import DOMAIN, MB_PER_GB, SCAN_INTERVAL_MINUTES

_LOGGER = logging.getLogger(__name__)


def _float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse(products: list[dict[str, Any]]) -> dict[str, Any]:
    active = [p for p in products if p.get("status") == "Active"]
    out: dict[str, Any] = {}

    data = next((p for p in active if p.get("specificationId") == "DATA_PACKAGE"), None)
    if data:
        # Główny, miesięczny pakiet ("OPL Data Asset"); FUP to osobna pula po wyczerpaniu.
        bal = next((b for b in data.get("balances", []) if "Asset" in (b.get("name") or "")), None)
        if bal:
            left, start = _float(bal.get("currentValue")), _float(bal.get("startingValue"))
            if left is not None and start:
                out["data_left_gb"] = round(left / MB_PER_GB, 2)
                out["data_total_gb"] = round(start / MB_PER_GB, 2)
                out["data_used_gb"] = round(max(start - left, 0) / MB_PER_GB, 2)
                out["data_used_percent"] = round(100 * max(start - left, 0) / start, 1)
                out["data_base_gb"] = round((_float(bal.get("grantValue")) or 0) / MB_PER_GB, 2)

    access = next((p for p in active if p.get("specificationId") == "MOBILE_ACCESS"), None)
    if access:
        out["renewal"] = dt_util.parse_datetime(access.get("anniversaryDate") or "")
        out["msisdn"] = (access.get("characteristic") or {}).get("msisdn")
        out["plan"] = data.get("offeringName") if data else access.get("offeringName")

    # recurringPriceDiscount to cena PO rabacie (nie kwota rabatu) — tyle pokazuje aplikacja.
    fee = 0.0
    for p in active:
        after = _float(p.get("recurringPriceDiscount"))
        fee += after if after is not None else (_float(p.get("recurringPrice")) or 0)
    out["monthly_fee"] = round(fee, 2)

    tenure = next(
        (b for p in active for b in p.get("balances", []) if b.get("name") == "Tenure Counter"), None
    )
    if tenure:
        out["tenure_months"] = int(_float(tenure.get("currentValue")) or 0)

    return out


UNPAID_STATES = {"UNPAID", "OVERDUE", "OPEN", "NEW", "PENDING", "DUE", "NIEOPLACONA", "NIEOPŁACONA"}
AMOUNT_KEYS = ("toPay", "amountDue", "amountToPay", "grossAmount", "totalAmount", "amount", "value")
SOON_DAYS = 7


def parse_invoices(invoices: list[dict[str, Any]]) -> dict[str, Any]:
    """Zaległe faktury; pola API nie są udokumentowane, więc czytamy je ostrożnie."""
    unpaid = []
    for inv in invoices:
        state = str(inv.get("status") or inv.get("paymentStatus") or "").upper()
        if state in UNPAID_STATES or inv.get("paid") is False or inv.get("isPaid") is False:
            unpaid.append(inv)
    amount = 0.0
    for inv in unpaid:
        amount += next((v for k in AMOUNT_KEYS if (v := _float(inv.get(k))) is not None), 0.0)
    return {"invoices_total": len(invoices), "unpaid_count": len(unpaid), "unpaid_amount": round(amount, 2)}


def parse_next_charge(numbers: dict[str, dict[str, Any]], wallet: float | None) -> dict[str, Any]:
    """Najbliższe odnowienie (suma opłat numerów odnawianych tego samego dnia) i czy portfel je pokryje."""
    upcoming = [(v["renewal"], v.get("monthly_fee") or 0.0) for v in numbers.values() if v.get("renewal")]
    if not upcoming:
        return {}
    when = min(d for d, _ in upcoming)
    amount = round(sum(f for d, f in upcoming if d.date() == when.date()), 2)
    days = (when - dt_util.utcnow()).total_seconds() / 86400
    shortfall = round(max(amount - wallet, 0), 2) if wallet is not None else None
    return {
        "next_charge_date": when,
        "next_charge_amount": amount,
        "wallet_shortfall": shortfall,
        "wallet_problem": bool(shortfall) and days <= SOON_DAYS,
    }


def parse_wallet(user: dict[str, Any]) -> float | None:
    wallet = next(
        (m for m in user.get("paymentMethod", []) if m.get("methodType") == "DIGITAL_WALLET" and m.get("active")),
        None,
    )
    return _float(((wallet or {}).get("details") or {}).get("amount"))


class NjuCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: NjuApi) -> None:
        super().__init__(
            hass, _LOGGER, name=DOMAIN, config_entry=entry,
            update_interval=timedelta(minutes=SCAN_INTERVAL_MINUTES),
        )
        self.api = api

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            user = await self.api.user()
            data: dict[str, Any] = {}
            for member in await self.api.group_members():
                products = await self.api.products(member["id"])
                parsed = parse(products)
                if parsed.get("msisdn"):
                    data[parsed["msisdn"]] = parsed
            wallet = parse_wallet(user)
            try:
                invoices = parse_invoices(await self.api.invoices())
            except NjuApiError:
                invoices = {}
            account = {"wallet": wallet, **invoices, **parse_next_charge(data, wallet)}
            account["payment_problem"] = bool(account.get("unpaid_count")) or bool(account.get("wallet_problem"))
            data["account"] = account
        except NjuAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except NjuApiError as err:
            raise UpdateFailed(str(err)) from err
        return data
