"""Names and defaults."""

DOMAIN = "pyplejd_ble_log"
NAME = "pyplejd BLE log"
DB_NAME = ".storage/pyplejd_ble.db"

CONF_LOGGING = "logging"  # field in the Configure dialog, mirrors the switch
CONF_DEBUG = "debug_lines"  # also keep pyplejd's own text lines
CONF_DAYS = "days"  # how long messages are kept
DEFAULT_DAYS = 7
MAX_ROWS = 1_000_000  # a ceiling on the database, whatever the days say

PAGE_URL = "pyplejd-ble-log"
STATIC_URL = "/pyplejd_ble_log_static"
