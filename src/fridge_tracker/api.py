"""Web app: a phone-friendly page to keep by the fridge.

uvicorn fridge_tracker.api:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .digest import daily_digest
from .inventory import Inventory
from .recipes import suggest
from .shelf_life import CATEGORIES, LOCATIONS, guess_category, shelf_life_days
from .store import Store

DB_PATH = os.environ.get("FRIDGE_DB", "data/fridge.db")
STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Fridge Tracker", version="0.1.0")


def inv() -> Inventory:
    return Inventory(Store(DB_PATH))


class NewItem(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    quantity: float = Field(default=1, gt=0)
    unit: str = Field(default="pcs", max_length=12)
    location: str = Field(default="fridge", pattern="^(fridge|freezer|pantry)$")
    category: str | None = None
    expires_on: date | None = None
    price: float | None = Field(default=None, ge=0)
    opened: bool = False
    staple: bool = False


class Amount(BaseModel):
    quantity: float | None = Field(default=None, gt=0)
    note: str = ""


class Move(BaseModel):
    location: str = Field(pattern="^(fridge|freezer|pantry)$")


class ShoppingItem(BaseModel):
    name: str = Field(min_length=1, max_length=80)


def _wrap(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta() -> dict:
    return {"locations": LOCATIONS, "categories": CATEGORIES}


@app.get("/api/guess")
def guess(name: str, location: str = "fridge") -> dict:
    category = guess_category(name)
    return {"category": category, "shelf_life_days": shelf_life_days(category, location)}


@app.get("/api/items")
def items(location: str | None = None) -> list[dict]:
    return inv().items(location)


@app.post("/api/items", status_code=201)
def add_item(item: NewItem) -> dict:
    return _wrap(inv().add, **item.model_dump())


@app.post("/api/items/{item_id}/consume")
def consume(item_id: int, body: Amount) -> dict:
    return _wrap(inv().consume, item_id, body.quantity)


@app.post("/api/items/{item_id}/discard")
def discard(item_id: int, body: Amount) -> dict:
    return _wrap(inv().discard, item_id, body.quantity, body.note)


@app.post("/api/items/{item_id}/open")
def open_item(item_id: int) -> dict:
    return _wrap(inv().open_item, item_id)


@app.post("/api/items/{item_id}/move")
def move(item_id: int, body: Move) -> dict:
    return _wrap(inv().move, item_id, body.location)


@app.get("/api/use-first")
def use_first() -> list[dict]:
    return inv().use_first()


@app.get("/api/recipes")
def recipes() -> list[dict]:
    return suggest(inv().items())


@app.get("/api/stats")
def stats(days: int = 30) -> dict:
    i = inv()
    return {"inventory": i.summary(), "waste": i.waste_stats(days)}


@app.get("/api/shopping")
def shopping() -> list[dict]:
    return inv().shopping_list()


@app.post("/api/shopping", status_code=201)
def add_shopping(body: ShoppingItem) -> dict:
    return {"id": inv().add_to_shopping_list(body.name, "added by hand")}


@app.post("/api/shopping/{list_id}/done")
def tick(list_id: int) -> dict:
    inv().tick_shopping_item(list_id)
    return {"ok": True}


@app.get("/api/digest", response_class=PlainTextResponse)
def digest() -> str:
    return daily_digest(inv())
