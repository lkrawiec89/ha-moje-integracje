"""Stałe integracji ZAKSA."""

DOMAIN = "zaksa"
BASE = "https://www.plusliga.pl"
ZAKSA_EVENTS_URL = "https://zaksa.pl/wp-json/wp/v2/spotkanie?per_page=100"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}
REFRESH_IDLE = 15 * 60  # brak meczu w pobliżu
REFRESH_NEAR = 60  # mecz trwa / zaczyna się za < 45 min / skończył się niedawno
PAGE_CACHE = 30 * 60  # games.html, table.html i terminarz zaksa.pl
