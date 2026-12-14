"""Constants for the Govee LED strips integration."""

DOMAIN = "govee"

CONF_DISABLE_ATTRIBUTE_UPDATES = "disable_attribute_updates"
CONF_OFFLINE_IS_OFF = "offline_is_off"
CONF_USE_ASSUMED_STATE = "use_assumed_state"

COLOR_TEMP_KELVIN_MIN = 2000
COLOR_TEMP_KELVIN_MAX = 9000

# Govee's cloud API allows 10,000 requests/day; each poll costs one request per
# device. 60s = 1,440 requests/day/device, leaving headroom for ~6 devices.
DEFAULT_POLL_INTERVAL = 60
