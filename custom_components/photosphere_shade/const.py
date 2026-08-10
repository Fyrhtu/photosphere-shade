"""Constants for Photosphere Shade."""

DOMAIN = "photosphere_shade"
NAME = "Photosphere Shade"
VERSION = "0.0.1"

# Config entry keys (expand in later phases)
CONF_NAME = "name"

# Default mode values for future cover control
MODE_CLOSED = "closed"
MODE_OPEN = "open"
MODE_AUTO = "auto"
MODE_MANUAL = "manual"
MODES = (MODE_CLOSED, MODE_OPEN, MODE_AUTO, MODE_MANUAL)

# Cover strategy (v1 priority)
STRATEGY_VENETIAN = "venetian"
