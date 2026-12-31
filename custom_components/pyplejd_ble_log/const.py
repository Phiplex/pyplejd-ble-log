"""Names and defaults."""

DOMAIN = "pyplejd_ble_log"
NAME = "pyplejd BLE log"
FILE_NAME = "pyplejd_ble.log"

CONF_LOGGING = "logging"  # field in the Configure dialog, mirrors the switch
CONF_FILE_MB = "file_mb"  # size of one file
CONF_OLD_FILES = "old_files"  # how many full files are kept besides the current one
DEFAULT_FILE_MB = 5
DEFAULT_OLD_FILES = 5
