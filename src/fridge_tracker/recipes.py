"""Suggest meals that use up the food closest to expiring.

Scoring rewards recipes that use urgent items and need few extra ingredients.
Pantry basics (oil, salt, spices) are assumed to be at home.
"""

from __future__ import annotations

from dataclasses import dataclass

PANTRY_BASICS = {"oil", "salt", "pepper", "spices", "water", "vinegar", "soy sauce", "garlic"}


@dataclass(frozen=True)
class Recipe:
    name: str
    ingredients: tuple[str, ...]
    minutes: int


RECIPES = [
    Recipe("Vegetable omelette", ("eggs", "pepper", "onion", "spinach", "cheese"), 15),
    Recipe("Fried rice", ("rice", "eggs", "carrot", "peas", "onion", "soy sauce"), 20),
    Recipe("Chicken stir fry", ("chicken", "pepper", "broccoli", "onion", "rice", "soy sauce"), 25),
    Recipe("Pasta with tomato and spinach", ("pasta", "tomato", "spinach", "onion", "cheese"), 20),
    Recipe("Shakshuka", ("eggs", "tomato", "pepper", "onion", "bread"), 25),
    Recipe("Greek salad", ("cucumber", "tomato", "feta", "onion", "lettuce"), 10),
    Recipe("Banana oat pancakes", ("banana", "oats", "eggs", "milk"), 15),
    Recipe("Smoothie", ("banana", "berries", "yoghurt", "milk"), 5),
    Recipe("Salmon with roast vegetables", ("salmon", "potato", "broccoli", "lemon"), 35),
    Recipe("Beef and vegetable curry", ("beef", "potato", "carrot", "onion", "rice", "cream"), 45),
    Recipe("Cheese toastie", ("bread", "cheese", "butter", "ham"), 10),
    Recipe("Minestrone soup", ("carrot", "onion", "tomato", "pasta", "beans", "zucchini"), 40),
    Recipe("Mushroom risotto", ("rice", "mushroom", "onion", "cheese", "butter"), 35),
    Recipe("Yoghurt bowl", ("yoghurt", "berries", "oats", "banana"), 5),
    Recipe("Chicken wrap", ("chicken", "tortilla", "lettuce", "tomato", "cheese"), 15),
    Recipe("Lentil dal", ("lentil", "onion", "tomato", "rice", "spinach"), 35),
]


def _matches(ingredient: str, item_name: str) -> bool:
    ingredient, item_name = ingredient.lower(), item_name.lower()
    return ingredient in item_name or item_name.rstrip("s") in ingredient


def suggest(items: list[dict], top: int = 5) -> list[dict]:
    """Rank recipes for the current inventory.

    items: active items with 'name' and 'days_left'.
    Each urgent item used scores higher the closer it is to expiry. Items already
    past their date are left out: those need checking, not cooking.
    """
    items = [i for i in items if i["days_left"] >= 0]
    results = []
    for recipe in RECIPES:
        used, missing, score = [], [], 0.0
        for ingredient in recipe.ingredients:
            match = next((i for i in sorted(items, key=lambda x: x["days_left"]) if _matches(ingredient, i["name"])), None)
            if match:
                used.append(match["name"])
                urgency = 3.0 if match["days_left"] == 0 else 2.0 if match["days_left"] <= 2 else 1.0
                score += urgency
            elif ingredient not in PANTRY_BASICS:
                missing.append(ingredient)
        if not used:
            continue
        score -= 0.75 * len(missing)
        results.append({"recipe": recipe.name, "minutes": recipe.minutes, "uses": used, "missing": missing, "score": round(score, 2)})
    results.sort(key=lambda r: (-r["score"], len(r["missing"]), r["minutes"]))
    return results[:top]
