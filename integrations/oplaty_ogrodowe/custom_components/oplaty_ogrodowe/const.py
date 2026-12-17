"""Constants for the Opłaty Ogrodowe (ROD) integration."""

DOMAIN = "oplaty_ogrodowe"

# Configuration options
CONF_CITY = "city"
CONF_GARDEN_ID = "garden_id"
CONF_GARDEN_NAME = "garden_name"
CONF_PLOT_ID = "plot_id"
CONF_PLOT_NUMBER = "plot_number"
CONF_PASSWORD = "password"
CONF_EMAIL = "email"

# API details discovered from mobile app
API_BASE_URL = "https://oplatyogrodowe.pl/aplikacja"
HEADER_API_KEY = "Piwonia"
HEADER_USER_AGENT = "OplatyOgrodoweApp/1.0"

# Default intervals
DEFAULT_SCAN_INTERVAL = 3600  # 1 hour
