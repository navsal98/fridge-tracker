"""Typical storage times, used to estimate an expiry date when the pack has none.

Values are conservative home-storage guidelines in days. They are estimates,
not food safety advice: a printed use-by date always takes priority.
"""

from __future__ import annotations

from datetime import date, timedelta

LOCATIONS = ("fridge", "freezer", "pantry")

# category: (fridge, freezer, pantry, once opened)
SHELF_LIFE: dict[str, tuple[int | None, int | None, int | None, int | None]] = {
    "dairy": (7, 90, None, 4),
    "cheese": (21, 180, None, 10),
    "eggs": (21, None, None, None),
    "meat": (3, 120, None, None),
    "poultry": (2, 270, None, None),
    "fish": (2, 90, None, None),
    "deli": (5, 60, None, 3),
    "leafy_greens": (5, None, None, 3),
    "vegetables": (7, 240, 7, None),
    "fruit": (7, 240, 5, None),
    "bread": (5, 90, 4, None),
    "leftovers": (3, 90, None, None),
    "cooked_grains": (4, 90, None, None),
    "sauces": (30, 180, 365, 30),
    "drinks": (7, None, 180, 5),
    "dry_goods": (None, None, 365, 90),
    "frozen_food": (None, 180, None, None),
    "other": (7, 90, 90, 5),
}

CATEGORIES = tuple(SHELF_LIFE)

_LOC_INDEX = {"fridge": 0, "freezer": 1, "pantry": 2}

# Keywords for guessing a category from an item name.
KEYWORDS = {
    "dairy": ["milk", "yoghurt", "yogurt", "cream", "butter", "quark", "kefir"],
    "cheese": ["cheese", "cheddar", "mozzarella", "parmesan", "feta", "gouda", "brie"],
    "eggs": ["egg"],
    "meat": ["beef", "pork", "lamb", "mince", "steak", "sausage"],
    "poultry": ["chicken", "turkey", "duck"],
    "fish": ["salmon", "fish", "tuna steak", "prawn", "shrimp", "cod"],
    "deli": ["ham", "salami", "bacon", "hummus"],
    "leafy_greens": ["spinach", "lettuce", "rocket", "arugula", "kale", "salad"],
    "vegetables": ["carrot", "pepper", "broccoli", "onion", "tomato", "cucumber", "zucchini", "mushroom", "potato", "garlic"],
    "fruit": ["apple", "banana", "berry", "berries", "grape", "orange", "lemon", "lime", "mango", "avocado"],
    "bread": ["bread", "bagel", "tortilla", "roll", "pita", "brezel", "pretzel"],
    "leftovers": ["leftover", "curry", "stew", "soup", "pasta bake"],
    "cooked_grains": ["cooked rice", "cooked pasta"],
    "sauces": ["ketchup", "mayo", "mustard", "sauce", "pesto", "jam", "dressing"],
    "drinks": ["juice", "oat drink", "soda"],
    "dry_goods": ["rice", "pasta", "flour", "oats", "lentil", "beans", "sugar", "cereal"],
    "frozen_food": ["frozen", "ice cream", "peas"],
}


def guess_category(name: str) -> str:
    text = name.lower()
    best, best_len = "other", 0
    for category, words in KEYWORDS.items():
        for word in words:
            if word in text and len(word) > best_len:
                best, best_len = category, len(word)
    return best


def shelf_life_days(category: str, location: str, opened: bool = False) -> int | None:
    if category not in SHELF_LIFE:
        category = "other"
    if location not in _LOC_INDEX:
        raise ValueError(f"location must be one of {LOCATIONS}")
    row = SHELF_LIFE[category]
    days = row[_LOC_INDEX[location]]
    if days is None:
        # Not normally stored here; fall back to the shortest known option.
        days = min(d for d in row[:3] if d is not None)
    if opened and row[3] is not None and location != "freezer":
        days = min(days, row[3])
    return days


def estimate_expiry(category: str, location: str, added_on: date, opened: bool = False) -> date:
    return added_on + timedelta(days=shelf_life_days(category, location, opened))
