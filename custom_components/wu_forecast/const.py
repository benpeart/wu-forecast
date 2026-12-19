"""Constants for the Weather Underground Forecast integration."""

DOMAIN = "wu_forecast"

CONF_API_KEY = "api_key"
CONF_LANGUAGE = "language"
CONF_STATION = "station"  # optional: look the forecast location up from a PWS id
CONF_INTERVAL = "interval"  # minutes between fetches
CONF_PROBLEM_AFTER = "problem_after"  # minutes without a successful fetch before it is a problem

DEFAULT_NAME = "Weather Underground"
DEFAULT_LANGUAGE = "en-US"
DEFAULT_INTERVAL = 30
MIN_INTERVAL = 10
MAX_INTERVAL = 360
DEFAULT_PROBLEM_AFTER = 120
MIN_PROBLEM_AFTER = 30
MAX_PROBLEM_AFTER = 1440

REQUEST_TIMEOUT = 20  # seconds

# The bundled dashboard card, served by Home Assistant and loaded on every dashboard.
CARD_URL = "/wu_forecast/wu-forecast-card.js"
CARD_FILE = "www/wu-forecast-card.js"
