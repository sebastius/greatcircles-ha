"""Constants for the Brainsmoke Great Circles integration."""

from datetime import timedelta

DOMAIN = "greatcircles"

CONF_ANIMATIONS = "animations"

SCAN_INTERVAL = timedelta(seconds=15)

# Auto-advance ("automatically go to the next animation") defaults, seconds.
DEFAULT_AUTO_INTERVAL = 300
MIN_AUTO_INTERVAL = 10
MAX_AUTO_INTERVAL = 3600

MANUFACTURER = "Brainsmoke"
MODEL = "Great Circles (leddriver3d)"

# Global controls rendered on the lamp's root page.
PATH_ON = "/on"
PATH_OFF = "/off"
PATH_NEXT = "/next"
PATH_PREVIOUS = "/previous"
PATH_BRIGHTNESS = "/brightness"
PATH_GAMMA = "/gamma"
