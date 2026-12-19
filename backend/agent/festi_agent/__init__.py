"""FestiSync AI agent: planning, calendar and event management."""

from .config import Settings, get_settings
from .core import FestiAgent

__all__ = ["FestiAgent", "Settings", "get_settings"]
__version__ = "1.0.0"
