"""Constants for Photosphere Shade."""

from datetime import timedelta

DOMAIN = "photosphere_shade"
NAME = "Photosphere Shade"
VERSION = "0.0.2"

# Config entry keys (expand in later phases)
CONF_NAME = "name"

# Coordinator poll — sun moves ~0.25°/min; 1 min is plenty for blinds.
UPDATE_INTERVAL = timedelta(minutes=1)

ATTR_LATITUDE = "latitude"
ATTR_LONGITUDE = "longitude"
ATTR_ELEVATION_M = "elevation_m"
ATTR_DECLINATION = "declination"
ATTR_EQUATION_OF_TIME = "equation_of_time"
ATTR_HOUR_ANGLE = "hour_angle"
ATTR_ELEVATION_TRUE = "elevation_true"
ATTR_CALCULATED_AT = "calculated_at"

# Default mode values for future cover control
MODE_CLOSED = "closed"
MODE_OPEN = "open"
MODE_AUTO = "auto"
MODE_MANUAL = "manual"
MODES = (MODE_CLOSED, MODE_OPEN, MODE_AUTO, MODE_MANUAL)

# Cover strategy (v1 priority)
STRATEGY_VENETIAN = "venetian"
