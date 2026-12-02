"""Konstanten für die Integration iCSee/XMEye – erstellt von Ramon Pfeiffer."""

DOMAIN = "icsee_xmeye"

CONF_HOSTS = "hosts"
CONF_STREAM = "stream"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_PORT = 34567
DEFAULT_USER = "admin"
DEFAULT_STREAM = "sub"
DEFAULT_SCAN_INTERVAL = 30

STREAM_OPTIONS = ["main", "sub", "none"]

PTZ_DIRECTIONS = {
    "up": "DirectionUp",
    "down": "DirectionDown",
    "left": "DirectionLeft",
    "right": "DirectionRight",
}
PTZ_COMMANDS = [
    "DirectionUp", "DirectionDown", "DirectionLeft", "DirectionRight",
    "DirectionLeftUp", "DirectionLeftDown", "DirectionRightUp", "DirectionRightDown",
    "ZoomTile", "ZoomWide", "FocusNear", "FocusFar",
]

DAYNIGHT_OPTIONS = {"auto": 0, "color": 1, "bw": 2, "auto2": 3}
LIGHT_MODES = {
    "close": "Close",
    "auto": "Auto",
    "intelligent": "Intelligent",
    "timing": "Timing",
    "keep_open": "KeepOpen",
}
