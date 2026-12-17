"""Klient API nju (Keycloak + brama aplikacji)."""

from __future__ import annotations

import time
from typing import Any

import aiohttp

from .const import API_URL, CLIENT_ID, IAM_URL


class NjuAuthError(Exception):
    """Błędny login/hasło albo wygasła sesja."""


class NjuApiError(Exception):
    """Błąd komunikacji z API."""


class NjuApi:
    def __init__(self, session: aiohttp.ClientSession, email: str, password: str) -> None:
        self._session = session
        self._email = email
        self._password = password
        self._access: str | None = None
        self._refresh: str | None = None
        self._expires = 0.0

    async def _token_request(self, data: dict[str, str]) -> bool:
        try:
            async with self._session.post(
                IAM_URL, data={"client_id": CLIENT_ID, "scope": "openid", **data},
                headers={"Accept-Language": "pl"}, timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status in (400, 401):
                    return False
                resp.raise_for_status()
                body = await resp.json()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise NjuApiError(str(err)) from err
        self._access = body["access_token"]
        self._refresh = body.get("refresh_token")
        self._expires = time.monotonic() + int(body.get("expires_in", 300)) - 60
        return True

    async def login(self) -> None:
        """Odświeża token, a gdy się nie da — loguje hasłem."""
        if self._refresh and await self._token_request(
            {"grant_type": "refresh_token", "refresh_token": self._refresh}
        ):
            return
        if not await self._token_request(
            {"grant_type": "password", "username": self._email, "password": self._password}
        ):
            raise NjuAuthError("Nieprawidłowy e-mail lub hasło")

    async def _get(self, path: str) -> Any:
        if not self._access or time.monotonic() >= self._expires:
            await self.login()
        for attempt in (0, 1):
            try:
                async with self._session.get(
                    API_URL + path,
                    headers={"Authorization": f"Bearer {self._access}", "Accept-Language": "pl"},
                    timeout=aiohttp.ClientTimeout(total=20),
                ) as resp:
                    if resp.status == 401 and attempt == 0:
                        self._access = None
                        await self.login()
                        continue
                    if resp.status == 401:
                        raise NjuAuthError("Brak autoryzacji")
                    resp.raise_for_status()
                    return await resp.json()
            except (aiohttp.ClientError, TimeoutError) as err:
                raise NjuApiError(str(err)) from err

    async def user(self) -> dict[str, Any]:
        return await self._get("/users")

    async def products(self, user_id: str | None = None) -> list[dict[str, Any]]:
        return await self._get("/products" + (f"?userId={user_id}" if user_id else ""))

    async def invoices(self) -> list[dict[str, Any]]:
        body = await self._get("/users/invoices")
        return body.get("invoice", []) if isinstance(body, dict) else []

    async def group_members(self) -> list[dict[str, Any]]:
        groups = await self._get("/groups")
        return [m for g in groups for m in g.get("members", [])]
