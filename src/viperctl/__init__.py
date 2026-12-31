"""Patriot Viper V770 lighting control."""

from .device import ViperV770
from .protocol import (
    COLORS,
    EFFECTS,
    PALM_EFFECTS,
    LightingState,
    PalmState,
)

__version__ = "0.1.0"
__all__ = [
    "COLORS",
    "EFFECTS",
    "PALM_EFFECTS",
    "LightingState",
    "PalmState",
    "ViperV770",
    "__version__",
]
