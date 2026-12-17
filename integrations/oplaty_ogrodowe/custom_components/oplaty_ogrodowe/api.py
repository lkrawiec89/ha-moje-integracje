"""API client for Opłaty Ogrodowe (ROD)."""
from __future__ import annotations

import json
import logging
import re
from typing import Any
import aiohttp

from .const import (
    API_BASE_URL,
    HEADER_API_KEY,
    HEADER_USER_AGENT,
)

_LOGGER = logging.getLogger(__name__)


class OplatyOgrodoweAuthError(Exception):
    """Exception raised on invalid authentication or expired session."""


class OplatyOgrodoweApiError(Exception):
    """Exception raised on general API errors."""


class OplatyOgrodoweApiClient:
    """Client for interacting with the oklatyogrodowe.pl mobile API."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        """Initialize the API client."""
        self._session = session

    def _get_headers(self, session_token: str | None = None) -> dict[str, str]:
        """Construct request headers required by the backend."""
        headers = {
            "User-Agent": HEADER_USER_AGENT,
            "X-API-KEY": HEADER_API_KEY,
            "Accept": "application/json",
        }
        if session_token:
            headers["X-SESSION-ID"] = session_token
            headers["X-DZ-TOKEN"] = session_token
        return headers

    async def async_get_gardens(self) -> list[dict[str, Any]]:
        """Fetch list of all cities and available ROD gardens."""
        url = f"{API_BASE_URL}/get_gardens.php"
        headers = self._get_headers()
        try:
            async with self._session.get(url, headers=headers, timeout=15) as resp:
                if resp.status != 200:
                    raise OplatyOgrodoweApiError(f"Failed to fetch gardens: HTTP {resp.status}")
                data = await resp.json(content_type=None)
                if isinstance(data, list):
                    return data
                return []
        except aiohttp.ClientError as err:
            raise OplatyOgrodoweApiError(f"Network error while fetching gardens: {err}") from err

    async def async_get_plots(self, garden_id: str) -> list[dict[str, Any]]:
        """Fetch list of plots for a given garden."""
        url = f"{API_BASE_URL}/get_dzialki.php?ogrod_id={garden_id}"
        headers = self._get_headers()
        try:
            async with self._session.get(url, headers=headers, timeout=15) as resp:
                if resp.status != 200:
                    raise OplatyOgrodoweApiError(f"Failed to fetch plots: HTTP {resp.status}")
                data = await resp.json(content_type=None)
                if isinstance(data, dict) and "dane" in data:
                    return data["dane"]
                if isinstance(data, list):
                    return data
                return []
        except aiohttp.ClientError as err:
            raise OplatyOgrodoweApiError(f"Network error while fetching plots: {err}") from err

    async def async_get_garden_details(self, garden_id: str) -> dict[str, Any]:
        """Fetch general information about the garden."""
        url = f"{API_BASE_URL}/dane_ogrodu.php?ogrod_id={garden_id}"
        headers = self._get_headers()
        try:
            async with self._session.get(url, headers=headers, timeout=15) as resp:
                if resp.status == 200:
                    return await resp.json(content_type=None)
                return {}
        except Exception as err:
            _LOGGER.warning("Could not fetch garden details: %s", err)
            return {}

    async def async_login(
        self,
        garden_id: str,
        plot_id: str,
        password: str,
        email: str = "",
    ) -> dict[str, Any]:
        """Authenticate user and obtain session token."""
        url = f"{API_BASE_URL}/logoapp.php"
        headers = self._get_headers()
        headers["Content-Type"] = "application/x-www-form-urlencoded"

        payload = {
            "ogrod_id": garden_id,
            "dzialka_id": plot_id,
            "pinhaslo": password,
            "adresemail": email,
        }

        try:
            async with self._session.post(url, data=payload, headers=headers, timeout=15) as resp:
                raw_text = await resp.text()

                if resp.status != 200:
                    raise OplatyOgrodoweAuthError(f"Login failed: HTTP {resp.status}")

                trimmed = raw_text.strip()

                # If server returns HTML instead of JSON, it's an error message
                if trimmed.startswith("<") or not trimmed.startswith("{"):
                    clean = re.sub(r"<[^>]+>", " ", trimmed)
                    clean = " ".join(clean.split())
                    _LOGGER.warning("Login returned HTML message: %s", clean)
                    if "niepoprawne hasło" in clean.lower():
                        raise OplatyOgrodoweAuthError("Niepoprawne hasło")
                    if "błędny pin" in clean.lower():
                        raise OplatyOgrodoweAuthError("Błędny PIN działki")
                    if "zablokowane" in clean.lower() or "za dużo prób" in clean.lower():
                        raise OplatyOgrodoweAuthError("Konto zablokowane na 15 minut (zbyt wiele prób)")
                    raise OplatyOgrodoweAuthError(clean or "Błąd logowania")

                try:
                    data = json.loads(trimmed)
                except json.JSONDecodeError as err:
                    raise OplatyOgrodoweAuthError(f"Niepoprawna odpowiedź serwera: {err}") from err

                if "error" in data:
                    raise OplatyOgrodoweAuthError(data["error"])

                token = data.get("token")
                dane = data.get("dane", [])

                if not token:
                    raise OplatyOgrodoweAuthError("Brak tokena sesyjnego w odpowiedzi serwera")

                plot_number = str(dane[0]) if len(dane) > 0 and dane[0] else plot_id
                plot_holder_id = str(dane[20]) if len(dane) > 20 and dane[20] else "1"

                user_details = {}
                if isinstance(dane, list) and len(dane) >= 16:
                    user_details = {
                        "numer_dzialki": str(dane[0] or ""),
                        "kod_pocztowy": str(dane[1] or ""),
                        "miasto": str(dane[2] or ""),
                        "adres": str(dane[3] or ""),
                        "czy_malzonek": bool(dane[11] == 1 or dane[11] == "1") if len(dane) > 11 else False,
                        "dzialkowiec": str(dane[12] or "") if len(dane) > 12 else "",
                        "malzonek": str(dane[13] or "") if len(dane) > 13 else "",
                        "telefon": str(dane[14] or "") if len(dane) > 14 else "",
                        "email": str(dane[15] or "") if len(dane) > 15 else "",
                        "telefon_malzonka": str(dane[16] or "") if len(dane) > 16 else "",
                        "email_malzonka": str(dane[17] or "") if len(dane) > 17 else "",
                        "id_dzialki": str(dane[18] or "") if len(dane) > 18 else "",
                        "nr_indeksu": str(dane[19] or "") if len(dane) > 19 else "",
                        "powierzchnia": str(dane[20] or "") if len(dane) > 20 else "",
                    }

                return {
                    "token": token,
                    "plot_number": plot_number,
                    "plot_holder_id": plot_holder_id,
                    "raw_dane": dane,
                    "user_details": user_details,
                }
        except aiohttp.ClientError as err:
            raise OplatyOgrodoweApiError(f"Błąd sieci podczas logowania: {err}") from err

    async def async_get_plot_details(
        self,
        garden_id: str,
        plot_id: str,
        session_token: str,
    ) -> dict[str, Any]:
        """Fetch formal plot information."""
        url = f"{API_BASE_URL}/get_dane_dzialki.php?ogrod_id={garden_id}&dzialka_id={plot_id}"
        headers = self._get_headers(session_token)
        async with self._session.get(url, headers=headers, timeout=15) as resp:
            if resp.status == 401:
                raise OplatyOgrodoweAuthError("Session expired")
            if resp.status == 200:
                return await resp.json(content_type=None)
            return {}

    async def async_get_payments(
        self,
        garden_id: str,
        plot_id: str,
        plot_number: str,
        plot_holder_id: str,
        session_token: str,
    ) -> dict[str, Any]:
        """Fetch payment status and balance."""
        url = f"{API_BASE_URL}/platnosc.php"
        headers = self._get_headers(session_token)
        headers["Content-Type"] = "application/x-www-form-urlencoded"

        payload = {
            "ogrod_id": garden_id,
            "dzialka_id": plot_id,
            "nrIndeksu": plot_number,
            "dzialkowiec": plot_holder_id,
        }

        async with self._session.post(url, data=payload, headers=headers, timeout=15) as resp:
            if resp.status == 401:
                raise OplatyOgrodoweAuthError("Session expired")
            if resp.status == 200:
                return await resp.json(content_type=None)
            return {}

    async def async_get_meter_readings(
        self,
        garden_id: str,
        plot_id: str,
        session_token: str,
    ) -> list[dict[str, Any]]:
        """Fetch meter readings (water, electricity)."""
        url = f"{API_BASE_URL}/odczyty.php?ogrod_id={garden_id}&dzialka_id={plot_id}"
        headers = self._get_headers(session_token)
        async with self._session.get(url, headers=headers, timeout=15) as resp:
            if resp.status == 401:
                raise OplatyOgrodoweAuthError("Session expired")
            if resp.status == 200:
                data = await resp.json(content_type=None)
                if isinstance(data, dict):
                    return data.get("odczyty", [])
                if isinstance(data, list):
                    return data
            return []

    async def async_get_announcements(
        self,
        garden_id: str,
        session_token: str,
    ) -> list[dict[str, Any]]:
        """Fetch official announcements from garden management."""
        url = f"{API_BASE_URL}/komunikaty.php?ogrod_id={garden_id}"
        headers = self._get_headers(session_token)
        async with self._session.get(url, headers=headers, timeout=15) as resp:
            if resp.status == 401:
                raise OplatyOgrodoweAuthError("Session expired")
            if resp.status == 200:
                data = await resp.json(content_type=None)
                if isinstance(data, dict):
                    return data.get("komunikaty", [])
                if isinstance(data, list):
                    return data
            return []

    async def async_get_community_work(
        self,
        garden_id: str,
        plot_id: str,
        session_token: str,
    ) -> dict[str, Any]:
        """Fetch community work (prace społeczne) details."""
        url = f"{API_BASE_URL}/get_prace_spoleczne.php?ogrod_id={garden_id}&dzialka_id={plot_id}"
        headers = self._get_headers(session_token)
        try:
            async with self._session.get(url, headers=headers, timeout=15) as resp:
                if resp.status == 401:
                    raise OplatyOgrodoweAuthError("Session expired")
                if resp.status == 200:
                    return await resp.json(content_type=None)
                return {}
        except Exception:
            return {}

    async def async_submit_meter_reading(
        self,
        garden_id: str,
        meter_id: str,
        reading_value: float | str,
        session_token: str,
    ) -> dict[str, Any]:
        """Submit a new meter reading to ROD backend."""
        url = f"{API_BASE_URL}/zapisz_odczyt_publiczny.php"
        headers = self._get_headers(session_token)
        headers["Content-Type"] = "application/x-www-form-urlencoded"

        payload = {
            "ogrod_id": garden_id,
            "idlicznika": str(meter_id),
            "nowy_odczyt": str(reading_value),
        }

        try:
            async with self._session.post(url, data=payload, headers=headers, timeout=15) as resp:
                if resp.status == 401:
                    raise OplatyOgrodoweAuthError("Session expired")
                if resp.status != 200:
                    raise OplatyOgrodoweApiError(f"HTTP {resp.status} while submitting meter reading")
                data = await resp.json(content_type=None)
                if isinstance(data, dict):
                    if data.get("error"):
                        raise OplatyOgrodoweApiError(data.get("message") or data.get("error"))
                    return data
                return {"status": "ok", "raw": data}
        except aiohttp.ClientError as err:
            raise OplatyOgrodoweApiError(f"Błąd sieci podczas wysyłania odczytu: {err}") from err

    async def async_mark_announcement_read(
        self,
        garden_id: str,
        announcement_id: str,
        session_token: str,
    ) -> bool:
        """Mark an announcement as read."""
        url = f"{API_BASE_URL}/komunikat_oznacz_przeczytany.php"
        headers = self._get_headers(session_token)
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        payload = {
            "ogrod_id": garden_id,
            "id": str(announcement_id),
        }
        try:
            async with self._session.post(url, data=payload, headers=headers, timeout=15) as resp:
                return resp.status == 200
        except Exception:
            return False

