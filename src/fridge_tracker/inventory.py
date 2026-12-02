"""Business logic: adding food, using it up, and seeing what needs eating first."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from .shelf_life import CATEGORIES, LOCATIONS, estimate_expiry, guess_category
from .store import Store

USE_SOON_DAYS = 2


@dataclass(frozen=True)
class Status:
    label: str  # expired, today, soon, ok
    days_left: int


def status_for(expires_on: date, today: date) -> Status:
    days = (expires_on - today).days
    if days < 0:
        return Status("expired", days)
    if days == 0:
        return Status("today", days)
    if days <= USE_SOON_DAYS:
        return Status("soon", days)
    return Status("ok", days)


class Inventory:
    def __init__(self, store: Store, today: date | None = None) -> None:
        self.store = store
        self._today = today

    @property
    def today(self) -> date:
        return self._today or date.today()  # noqa: DTZ011  local date is what "use by today" means at home

    # ---- adding and changing items ----------------------------------------------

    def add(
        self,
        name: str,
        quantity: float = 1,
        unit: str = "pcs",
        location: str = "fridge",
        category: str | None = None,
        expires_on: date | None = None,
        price: float | None = None,
        opened: bool = False,
        staple: bool = False,
        barcode: str | None = None,
    ) -> dict[str, Any]:
        name = name.strip()
        if not name:
            raise ValueError("Name is required")
        if location not in LOCATIONS:
            raise ValueError(f"location must be one of {LOCATIONS}")
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        category = category or guess_category(name)
        if category not in CATEGORIES:
            raise ValueError(f"Unknown category {category}")
        source = "label" if expires_on else "estimated"
        expires_on = expires_on or estimate_expiry(category, location, self.today, opened)
        item_id = self.store.execute(
            "INSERT INTO items (name, category, location, quantity, unit, price, added_on, expires_on, expiry_source, opened, staple, barcode) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                name,
                category,
                location,
                quantity,
                unit,
                price,
                self.today.isoformat(),
                expires_on.isoformat(),
                source,
                int(opened),
                int(staple),
                barcode,
            ),
        )
        self._event(item_id, "added", quantity, price or 0)
        return self.get(item_id)

    def get(self, item_id: int) -> dict[str, Any]:
        rows = self.store.query("SELECT * FROM items WHERE id = ?", (item_id,))
        if not rows:
            raise KeyError(f"No item {item_id}")
        return self._decorate(rows[0])

    def open_item(self, item_id: int) -> dict[str, Any]:
        """Mark as opened. Opening shortens the remaining life for many foods (milk, sauces, deli)."""
        item = self.get(item_id)
        if item["opened"]:
            return item
        opened_expiry = estimate_expiry(item["category"], item["location"], self.today, opened=True)
        new_expiry = min(date.fromisoformat(item["expires_on"]), opened_expiry)
        self.store.execute("UPDATE items SET opened = 1, expires_on = ? WHERE id = ?", (new_expiry.isoformat(), item_id))
        self._event(item_id, "opened")
        return self.get(item_id)

    def move(self, item_id: int, location: str) -> dict[str, Any]:
        """Move an item, e.g. into the freezer to save it. Freezing restarts the clock."""
        if location not in LOCATIONS:
            raise ValueError(f"location must be one of {LOCATIONS}")
        item = self.get(item_id)
        new_expiry = estimate_expiry(item["category"], location, self.today, bool(item["opened"]))
        if location != "freezer":
            new_expiry = min(new_expiry, date.fromisoformat(item["expires_on"])) if item["location"] != "freezer" else new_expiry
        self.store.execute(
            "UPDATE items SET location = ?, expires_on = ?, expiry_source = 'estimated' WHERE id = ?", (location, new_expiry.isoformat(), item_id)
        )
        self._event(item_id, "moved", note=f"{item['location']} -> {location}")
        return self.get(item_id)

    def consume(self, item_id: int, quantity: float | None = None) -> dict[str, Any]:
        return self._remove(item_id, quantity, "consumed")

    def discard(self, item_id: int, quantity: float | None = None, note: str = "") -> dict[str, Any]:
        return self._remove(item_id, quantity, "discarded", note)

    def _remove(self, item_id: int, quantity: float | None, kind: str, note: str = "") -> dict[str, Any]:
        item = self.get(item_id)
        if not item["active"]:
            raise ValueError(f"{item['name']} is already used up")
        qty = item["quantity"] if quantity is None else quantity
        if qty <= 0 or qty > item["quantity"] + 1e-9:
            raise ValueError(f"quantity must be between 0 and {item['quantity']}")
        unit_price = self._unit_price(item_id, item)
        remaining = round(item["quantity"] - qty, 4)
        self.store.execute("UPDATE items SET quantity = ?, active = ? WHERE id = ?", (remaining, int(remaining > 0), item_id))
        self._event(item_id, kind, qty, round(unit_price * qty, 2), note)
        if remaining <= 0 and item["staple"]:
            self.add_to_shopping_list(item["name"], reason="staple ran out")
        return self.get(item_id)

    def _unit_price(self, item_id: int, item: dict[str, Any]) -> float:
        if not item["price"]:
            return 0.0
        added = self.store.query("SELECT quantity FROM events WHERE item_id = ? AND kind = 'added'", (item_id,))
        original = added[0]["quantity"] if added else item["quantity"]
        return item["price"] / original if original else 0.0

    def _event(self, item_id: int, kind: str, quantity: float = 0, value: float = 0, note: str = "") -> None:
        self.store.execute(
            "INSERT INTO events (item_id, kind, quantity, value, happened_on, note) VALUES (?,?,?,?,?,?)",
            (item_id, kind, quantity, value, self.today.isoformat(), note),
        )

    # ---- views ------------------------------------------------------------------------

    def _decorate(self, row: dict[str, Any]) -> dict[str, Any]:
        st = status_for(date.fromisoformat(row["expires_on"]), self.today)
        return {
            **row,
            "opened": bool(row["opened"]),
            "staple": bool(row["staple"]),
            "active": bool(row["active"]),
            "status": st.label,
            "days_left": st.days_left,
        }

    def items(self, location: str | None = None) -> list[dict[str, Any]]:
        sql, params = "SELECT * FROM items WHERE active = 1", []
        if location:
            sql += " AND location = ?"
            params.append(location)
        rows = [self._decorate(r) for r in self.store.query(sql + " ORDER BY expires_on, name", tuple(params))]
        return rows

    def use_first(self, within_days: int = USE_SOON_DAYS) -> list[dict[str, Any]]:
        """Expired, due today and due soon, most urgent first. Frozen food is excluded."""
        return [i for i in self.items() if i["days_left"] <= within_days and i["location"] != "freezer"]

    def summary(self) -> dict[str, Any]:
        items = self.items()
        counts: dict[str, int] = defaultdict(int)
        for i in items:
            counts[i["status"]] += 1
        by_location: dict[str, int] = defaultdict(int)
        for i in items:
            by_location[i["location"]] += 1
        return {"total": len(items), "by_status": dict(counts), "by_location": dict(by_location)}

    def waste_stats(self, days: int = 30) -> dict[str, Any]:
        since = (self.today - timedelta(days=days)).isoformat()
        rows = self.store.query(
            "SELECT e.kind, e.value, i.category, i.name FROM events e JOIN items i ON i.id = e.item_id "
            "WHERE e.kind IN ('consumed','discarded') AND e.happened_on >= ?",
            (since,),
        )
        used = [r for r in rows if r["kind"] == "consumed"]
        wasted = [r for r in rows if r["kind"] == "discarded"]
        by_cat: dict[str, int] = defaultdict(int)
        for r in wasted:
            by_cat[r["category"]] += 1
        total = len(used) + len(wasted)
        return {
            "period_days": days,
            "items_used": len(used),
            "items_wasted": len(wasted),
            "waste_rate": round(len(wasted) / total, 3) if total else 0.0,
            "value_wasted": round(sum(r["value"] for r in wasted), 2),
            "most_wasted_categories": sorted(by_cat.items(), key=lambda kv: -kv[1])[:3],
        }

    # ---- shopping list ----------------------------------------------------------------

    def add_to_shopping_list(self, name: str, reason: str = "") -> int:
        existing = self.store.query("SELECT id FROM shopping_list WHERE lower(name) = lower(?) AND done = 0", (name,))
        if existing:
            return existing[0]["id"]
        return self.store.execute("INSERT INTO shopping_list (name, reason, added_on) VALUES (?,?,?)", (name, reason, self.today.isoformat()))

    def shopping_list(self) -> list[dict[str, Any]]:
        return self.store.query("SELECT * FROM shopping_list WHERE done = 0 ORDER BY added_on, name")

    def tick_shopping_item(self, list_id: int) -> None:
        self.store.execute("UPDATE shopping_list SET done = 1 WHERE id = ?", (list_id,))
