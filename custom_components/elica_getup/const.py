"""Constants for the Elica Getup integration."""
from __future__ import annotations

DOMAIN = "elica_getup"

URL_TOKEN = "https://cloudprod.elica.com/eiot-api/v1/oauth/token"
URL_DEVICES = "https://cloudprod.elica.com/eiot-api/v1/devices"
URL_PRESETS_START = "https://cloudprod.elica.com/eiot-api/v1/presets/start"

# Public client credentials for the Elica Connect API
_A = "ZWlvdC1hcHA6"
_B = "VnF3RzFLVEI3N1VlUk91"
AUTH_BASIC = f"Basic {_A}{_B}"

# Config & options keys
CONF_APP_UUID = "app_uuid"
CONF_DEVICE_NAME = "device_name"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_MOVEMENT_DURATION = "movement_duration"
CONF_AUTO_CLOSE_ON_FAN_OFF = "auto_close_on_fan_off"

# Defaults
DEFAULT_DEVICE_NAME = "Elica Getup"
DEFAULT_SCAN_INTERVAL = 30
DEFAULT_MOVEMENT_DURATION = 28
DEFAULT_AUTO_CLOSE_ON_FAN_OFF = False
DEFAULT_TIMEOUT = 15

# Elica dataModel capability keys
CAP_POSITION = "53"
CAP_FAN_MODE = "64"
CAP_LIGHT_ENABLE = "71"
CAP_LIGHT_BRIGHTNESS = "96"
CAP_FAN_SPEED = "110"

DATA_MODEL_KEYS = (
    CAP_FAN_MODE,
    CAP_LIGHT_ENABLE,
    CAP_LIGHT_BRIGHTNESS,
    CAP_FAN_SPEED,
    CAP_POSITION,
)

# Hood position values
POS_OPEN = 1
POS_CLOSE_CMD = 0
POS_CLOSED_STATE = 4

# Fan mode values
FAN_MODE_MANUAL = 1
FAN_MODE_BOOST_1 = 4
FAN_MODE_BOOST_2 = 8

ORDERED_NAMED_FAN_SPEEDS = ["1", "2", "3", "Boost 1", "Boost 2"]

SPEED_TO_CAPS: dict[str, dict[str, int]] = {
    "1": {CAP_FAN_MODE: FAN_MODE_MANUAL, CAP_FAN_SPEED: 1},
    "2": {CAP_FAN_MODE: FAN_MODE_MANUAL, CAP_FAN_SPEED: 2},
    "3": {CAP_FAN_MODE: FAN_MODE_MANUAL, CAP_FAN_SPEED: 3},
    "Boost 1": {CAP_FAN_MODE: FAN_MODE_BOOST_1},
    "Boost 2": {CAP_FAN_MODE: FAN_MODE_BOOST_2},
}

FAN_OFF_CAPS: dict[str, int] = {
    CAP_FAN_MODE: FAN_MODE_MANUAL,
    CAP_FAN_SPEED: 0,
}

# Filter keys
FILTER_GREASE = "filter_grease"
FILTER_CHARCOAL = "filter_charcoal"
FILTERS_BY_TYPE = "filters_by_type"
