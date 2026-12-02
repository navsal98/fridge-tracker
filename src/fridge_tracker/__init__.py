"""Fridge Tracker: keep track of food at home, eat what expires first, waste less."""

from .inventory import Inventory
from .recipes import suggest
from .store import Store

__all__ = ["Inventory", "Store", "suggest"]
__version__ = "0.1.0"
