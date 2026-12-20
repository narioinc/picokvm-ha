"""Constants for the Luckfox PicoKVM integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "picokvm"

CONF_URL: Final = "url"
CONF_PASSWORD: Final = "password"
CONF_VERIFY_SSL: Final = "verify_ssl"
CONF_SCAN_INTERVAL: Final = "scan_interval"

DEFAULT_SCAN_INTERVAL: Final = 15
MIN_SCAN_INTERVAL: Final = 5
MAX_SCAN_INTERVAL: Final = 300
DEFAULT_TIMEOUT: Final = 10.0
DEFAULT_VERIFY_SSL: Final = False

UPDATE_INTERVAL: Final = timedelta(seconds=DEFAULT_SCAN_INTERVAL)

# API paths
RPC_PATH: Final = "/api/rpc"
LOGIN_PATH: Final = "/auth/login-local"

# Virtual media modes
MEDIA_MODE_CDROM: Final = "cdrom"
MEDIA_MODE_DISK: Final = "disk"

# Power defaults
DEFAULT_POWER_LONG_PRESS_DURATION: Final = 6.0
MIN_POWER_LONG_PRESS_DURATION: Final = 1.0
MAX_POWER_LONG_PRESS_DURATION: Final = 15.0

# Service names
SERVICE_POWER_LONG_PRESS: Final = "power_long_press"
SERVICE_TYPE_TEXT: Final = "type_text"
SERVICE_KEY_PRESS: Final = "key_press"
SERVICE_KEY_COMBO: Final = "key_combo"
SERVICE_CLICK: Final = "click"
SERVICE_SEND_WOL: Final = "send_wol"
SERVICE_MOUNT_HTTP: Final = "mount_http"
SERVICE_MOUNT_STORAGE: Final = "mount_storage"
SERVICE_MOUNT_BUILT_IN: Final = "mount_built_in"
SERVICE_UNMOUNT_IMAGE: Final = "unmount_image"
SERVICE_RPC: Final = "rpc"

# Service attributes
ATTR_DEVICE_ID: Final = "device_id"
ATTR_TEXT: Final = "text"
ATTR_DELAY_MS: Final = "delay_ms"
ATTR_KEY: Final = "key"
ATTR_COMBO: Final = "combo"
ATTR_X: Final = "x"
ATTR_Y: Final = "y"
ATTR_BUTTON: Final = "button"
ATTR_MAC_ADDRESS: Final = "mac_address"
ATTR_URL: Final = "url"
ATTR_MODE: Final = "mode"
ATTR_FILENAME: Final = "filename"
ATTR_METHOD: Final = "method"
ATTR_PARAMS: Final = "params"
ATTR_DURATION: Final = "duration"
