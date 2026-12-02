from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from fridge_tracker import api
from fridge_tracker.cli import load_demo, main
from fridge_tracker.digest import daily_digest
from fridge_tracker.inventory import Inventory, status_for
from fridge_tracker.recipes import suggest
from fridge_tracker.shelf_life import estimate_expiry, guess_category, shelf_life_days
from fridge_tracker.store import Store

TODAY = date(2026, 12, 2)


@pytest.fixture
def inv(tmp_path):
    return Inventory(Store(tmp_path / "f.db"), today=TODAY)


# ---- shelf life ---------------------------------------------------------------


@pytest.mark.parametrize(
    "name,category",
    [
        ("Whole milk", "dairy"),
        ("Cheddar cheese", "cheese"),
        ("Chicken thighs", "poultry"),
        ("Cooked rice", "cooked_grains"),
        ("Basmati rice", "dry_goods"),
        ("Baby spinach", "leafy_greens"),
        ("Mystery box", "other"),
    ],
)
def test_guess_category(name, category):
    assert guess_category(name) == category


def test_shelf_life_by_location_and_opening():
    assert shelf_life_days("poultry", "fridge") == 2
    assert shelf_life_days("poultry", "freezer") == 270
    assert shelf_life_days("dairy", "fridge", opened=True) == 4
    assert shelf_life_days("dairy", "freezer", opened=True) == 90  # freezing ignores opening
    assert shelf_life_days("eggs", "pantry") == 21  # unusual storage falls back to the shortest known
    with pytest.raises(ValueError):
        shelf_life_days("dairy", "garage")


def test_status_labels():
    assert status_for(TODAY - timedelta(days=1), TODAY).label == "expired"
    assert status_for(TODAY, TODAY).label == "today"
    assert status_for(TODAY + timedelta(days=2), TODAY).label == "soon"
    assert status_for(TODAY + timedelta(days=3), TODAY).label == "ok"


# ---- inventory ----------------------------------------------------------------


def test_add_uses_label_date_or_estimate(inv):
    labelled = inv.add("Yoghurt", expires_on=TODAY + timedelta(days=10))
    assert labelled["expiry_source"] == "label" and labelled["days_left"] == 10
    est = inv.add("Chicken breast", 500, "g")
    assert est["category"] == "poultry" and est["expiry_source"] == "estimated"
    assert est["expires_on"] == estimate_expiry("poultry", "fridge", TODAY).isoformat()


def test_add_validation(inv):
    with pytest.raises(ValueError):
        inv.add("  ")
    with pytest.raises(ValueError):
        inv.add("Milk", quantity=0)
    with pytest.raises(ValueError):
        inv.add("Milk", location="car")


def test_opening_shortens_life(inv):
    milk = inv.add("Milk", expires_on=TODAY + timedelta(days=9))
    opened = inv.open_item(milk["id"])
    assert opened["opened"] and opened["days_left"] == 4


def test_freezing_extends_life(inv):
    chicken = inv.add("Chicken breast", expires_on=TODAY + timedelta(days=1))
    frozen = inv.move(chicken["id"], "freezer")
    assert frozen["location"] == "freezer" and frozen["days_left"] == 270


def test_use_first_is_ordered_and_skips_freezer(inv):
    inv.add("Spinach", expires_on=TODAY)
    inv.add("Cucumber", expires_on=TODAY - timedelta(days=1))
    inv.add("Rice", location="pantry", expires_on=TODAY + timedelta(days=200))
    inv.add("Peas", location="freezer", expires_on=TODAY - timedelta(days=5))
    assert [i["name"] for i in inv.use_first()] == ["Cucumber", "Spinach"]


def test_partial_consumption_and_waste_value(inv):
    item = inv.add("Strawberries", 400, "g", price=4.0)
    after = inv.consume(item["id"], 100)
    assert after["quantity"] == 300 and after["active"]
    inv.discard(item["id"])  # bin the rest
    stats = inv.waste_stats()
    assert stats["items_used"] == 1 and stats["items_wasted"] == 1
    assert stats["value_wasted"] == 3.0  # 300 g of a 4.00 / 400 g punnet
    assert stats["waste_rate"] == 0.5
    with pytest.raises(ValueError, match="already used up"):
        inv.consume(item["id"])


def test_cannot_take_more_than_there_is(inv):
    item = inv.add("Eggs", 6)
    with pytest.raises(ValueError):
        inv.consume(item["id"], 7)


def test_staple_goes_on_shopping_list_once(inv):
    milk = inv.add("Milk", staple=True)
    inv.consume(milk["id"])
    inv.add_to_shopping_list("milk")
    assert [s["name"] for s in inv.shopping_list()] == ["Milk"]
    inv.tick_shopping_item(inv.shopping_list()[0]["id"])
    assert inv.shopping_list() == []


# ---- recipes and digest ----------------------------------------------------------


def test_recipes_prefer_urgent_items():
    items = [
        {"name": "Eggs", "days_left": 10},
        {"name": "Spinach", "days_left": 0},
        {"name": "Cheddar cheese", "days_left": 1},
        {"name": "Bananas", "days_left": 15},
    ]
    top = suggest(items)[0]
    assert top["recipe"] == "Vegetable omelette"
    assert {"Spinach", "Eggs"} <= set(top["uses"])


def test_recipes_skip_expired_items():
    items = [{"name": "Cucumber", "days_left": -1}, {"name": "Tomato", "days_left": 1}]
    assert all("Cucumber" not in r["uses"] for r in suggest(items))


def test_recipes_empty_inventory():
    assert suggest([]) == []


def test_digest(inv):
    load_demo(inv)
    text = daily_digest(inv)
    assert "Eat first:" in text and "Spinach" in text and "Meal ideas:" in text


# ---- API and CLI ------------------------------------------------------------------


def test_api_flow(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DB_PATH", str(tmp_path / "api.db"))
    client = TestClient(api.app)
    assert client.get("/").status_code == 200
    created = client.post("/api/items", json={"name": "Milk", "quantity": 1, "unit": "l", "price": 1.3, "staple": True})
    assert created.status_code == 201
    item_id = created.json()["id"]
    assert client.get("/api/guess", params={"name": "salmon"}).json()["category"] == "fish"
    assert client.post(f"/api/items/{item_id}/open").json()["opened"] is True
    assert client.post(f"/api/items/{item_id}/consume", json={}).json()["active"] is False
    assert [s["name"] for s in client.get("/api/shopping").json()] == ["Milk"]
    assert client.post("/api/items/999/consume", json={}).status_code == 404
    assert client.post("/api/items", json={"name": "Milk", "location": "garage"}).status_code == 422
    assert "Fridge digest" in client.get("/api/digest").text
    assert client.get("/api/stats").json()["waste"]["items_used"] == 1


def test_cli(tmp_path, capsys):
    db = str(tmp_path / "cli.db")
    assert main(["--db", db, "demo"]) == 0
    assert main(["--db", db, "add", "Hummus", "--qty", "200", "--unit", "g"]) == 0
    assert "estimated for deli" in capsys.readouterr().out
    assert main(["--db", db, "list"]) == 0
    assert "Hummus" in capsys.readouterr().out
