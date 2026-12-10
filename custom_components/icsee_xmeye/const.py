"""Konstanten für die Integration iCSee/XMEye – erstellt von Ramon Pfeiffer."""
from urllib.parse import quote

DOMAIN = "icsee_xmeye"

CONF_HOSTS = "hosts"
CONF_STREAM = "stream"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_GITLAB_TOKEN = "gitlab_token"
# Ältere Einträge können noch den alten Schlüssel enthalten
CONF_GITEA_TOKEN = "gitea_token"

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

# GitLab-Repo (öffentlich) für die Update-Entität
REPO_OWNER = "ramon"
REPO_NAME = "ha-icsee-xmeye"
REPO_BASE = "https://gitlab.ramon-pfeiffer.de"
REPO_URL = f"{REPO_BASE}/{REPO_OWNER}/{REPO_NAME}"
REPO_PROJECT = quote(f"{REPO_OWNER}/{REPO_NAME}", safe="")
REPO_API = f"{REPO_BASE}/api/v4/projects/{REPO_PROJECT}"
REPO_RELEASES = f"{REPO_URL}/-/releases"
