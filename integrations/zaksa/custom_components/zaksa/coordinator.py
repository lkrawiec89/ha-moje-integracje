"""Pobieranie danych z PlusLigi i zaksa.pl."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
import re
import time
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from . import parser
from .const import BASE, DOMAIN, HEADERS, PAGE_CACHE, REFRESH_IDLE, REFRESH_NEAR, ZAKSA_EVENTS_URL

_LOGGER = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=20)


class ZaksaCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Odświeża co minutę w oknie meczowym, poza nim co 15 minut."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry,
                         update_interval=timedelta(seconds=REFRESH_IDLE))
        # Własna sesja: token csrf PlusLigi jest związany z ciasteczkami.
        self._session = async_create_clientsession(hass)
        self._html: str | None = None
        self._csrf: str | None = None
        self._events: list[dict[str, Any]] = []
        self._table_html: str | None = None
        self._pages_ts = 0.0
        self._table_ts = 0.0

    async def _get_text(self, url: str) -> str:
        async with self._session.get(url, headers=HEADERS, timeout=TIMEOUT) as resp:
            resp.raise_for_status()
            return await resp.text()

    async def _refresh_games_page(self) -> None:
        self._session.cookie_jar.clear()
        html = await self._get_text(f"{BASE}/games.html")
        match = re.search(r"gameList\?csrf=([0-9a-f]+)", html)
        if not match:
            raise UpdateFailed("Brak tokenu csrf na stronie PlusLigi")
        self._html, self._csrf, self._pages_ts = html, match.group(1), time.time()
        try:
            async with self._session.get(ZAKSA_EVENTS_URL, headers=HEADERS, timeout=TIMEOUT) as resp:
                resp.raise_for_status()
                self._events = await resp.json(content_type=None)
        except (aiohttp.ClientError, ValueError) as err:  # źródło pomocnicze
            _LOGGER.debug("zaksa.pl: %s", err)

    async def _fetch_live(self) -> dict[str, Any]:
        async with self._session.get(f"{BASE}/ajax/gameList?csrf={self._csrf}", headers=HEADERS,
                                     timeout=TIMEOUT) as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            if not self._html or time.time() - self._pages_ts > PAGE_CACHE:
                await self._refresh_games_page()
            live: dict[str, Any] | None
            try:
                live = await self._fetch_live()
            except (aiohttp.ClientError, ValueError):  # wygasła sesja: nowa i jeszcze raz
                await self._refresh_games_page()
                try:
                    live = await self._fetch_live()
                except (aiohttp.ClientError, ValueError) as err:
                    _LOGGER.debug("gameList: %s", err)
                    live = None
            if not self._table_html or time.time() - self._table_ts > PAGE_CACHE:
                try:
                    self._table_html = await self._get_text(f"{BASE}/table.html")
                    self._table_ts = time.time()
                except aiohttp.ClientError as err:
                    _LOGGER.debug("table: %s", err)
        except aiohttp.ClientError as err:
            raise UpdateFailed(f"Błąd pobierania danych PlusLigi: {err}") from err

        data = await self.hass.async_add_executor_job(self._build, live)
        self.update_interval = timedelta(seconds=REFRESH_NEAR if data["near"] else REFRESH_IDLE)
        return data

    def _build(self, live: dict[str, Any] | None) -> dict[str, Any]:
        now = datetime.now(parser.TZ)
        games = parser.merge_schedule(parser.parse_games(self._html, now),
                                      parser.parse_zaksa_pl(self._events), now)
        if live:
            parser.apply_live(games, live)
        table = parser.parse_table(self._table_html) if self._table_html else []
        state, attrs, has_current, _ = parser.build(games, table, now)
        return {"state": state, "attrs": attrs, "near": parser.near_window(games, now) or has_current}
