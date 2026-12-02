"""A short daily message: what to eat first, ideas for dinner, and what to buy."""

from __future__ import annotations

from .inventory import Inventory
from .recipes import suggest

LABELS = {"expired": "past date", "today": "use today", "soon": "use soon"}


def daily_digest(inv: Inventory) -> str:
    urgent = inv.use_first()
    lines = [f"Fridge digest for {inv.today.strftime('%a %d %b')}", ""]
    if urgent:
        lines.append("Eat first:")
        for i in urgent:
            when = "today" if i["days_left"] == 0 else f"{abs(i['days_left'])} day(s) ago" if i["days_left"] < 0 else f"in {i['days_left']} day(s)"
            lines.append(f"  - {i['name']} ({i['quantity']:g} {i['unit']}, {i['location']}): {LABELS[i['status']]}, date {when}")
    else:
        lines.append("Nothing urgent. Everything is within date.")

    ideas = suggest(inv.items(), top=3)
    if ideas:
        lines += ["", "Meal ideas:"]
        for r in ideas:
            extra = f", need {', '.join(r['missing'])}" if r["missing"] else ""
            lines.append(f"  - {r['recipe']} ({r['minutes']} min): uses {', '.join(r['uses'])}{extra}")

    shopping = inv.shopping_list()
    if shopping:
        lines += ["", "Shopping list: " + ", ".join(s["name"] for s in shopping)]

    stats = inv.waste_stats(30)
    if stats["items_used"] + stats["items_wasted"]:
        lines += ["", f"Last 30 days: {stats['items_wasted']} item(s) thrown away, {stats['waste_rate']:.0%} of food used up."]
    return "\n".join(lines)
