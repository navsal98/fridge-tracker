"""Command line use, handy for a daily cron job or quick adds.

fridge add "Milk" --qty 1 --unit l --price 1.29 --staple
fridge add "Chicken breast" --qty 500 --unit g --expires 2026-12-04
fridge list
fridge eat 3
fridge digest
fridge demo          # fill the database with sample groceries
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta

from .digest import daily_digest
from .inventory import Inventory
from .shelf_life import LOCATIONS
from .store import Store

MARK = {"expired": "!!", "today": "! ", "soon": "~ ", "ok": "  "}


def load_demo(inv: Inventory) -> None:
    """A realistic week of groceries with a few items already close to their date."""
    t = inv.today
    samples = [
        ("Milk", 1, "l", "fridge", t + timedelta(days=1), 1.29, True),
        ("Greek yoghurt", 500, "g", "fridge", t + timedelta(days=4), 2.49, False),
        ("Eggs", 10, "pcs", "fridge", t + timedelta(days=12), 3.19, True),
        ("Spinach", 200, "g", "fridge", t, 1.79, False),
        ("Chicken breast", 500, "g", "fridge", t + timedelta(days=1), 6.49, False),
        ("Feta cheese", 200, "g", "fridge", t + timedelta(days=9), 2.29, False),
        ("Cherry tomatoes", 250, "g", "fridge", t + timedelta(days=2), 1.99, False),
        ("Red pepper", 2, "pcs", "fridge", t + timedelta(days=5), 1.49, False),
        ("Cucumber", 1, "pcs", "fridge", t - timedelta(days=1), 0.79, False),
        ("Bananas", 5, "pcs", "pantry", t + timedelta(days=2), 1.39, True),
        ("Sourdough bread", 1, "pcs", "pantry", t + timedelta(days=3), 3.50, False),
        ("Basmati rice", 1, "kg", "pantry", t + timedelta(days=300), 2.99, True),
        ("Frozen peas", 750, "g", "freezer", t + timedelta(days=150), 1.89, False),
        ("Salmon fillets", 2, "pcs", "freezer", t + timedelta(days=60), 7.99, False),
    ]
    for name, qty, unit, loc, exp, price, staple in samples:
        inv.add(name, qty, unit, loc, expires_on=exp, price=price, staple=staple)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fridge")
    parser.add_argument("--db", default="data/fridge.db")
    sub = parser.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add")
    a.add_argument("name")
    a.add_argument("--qty", type=float, default=1)
    a.add_argument("--unit", default="pcs")
    a.add_argument("--where", default="fridge", choices=LOCATIONS)
    a.add_argument("--expires", type=date.fromisoformat, help="date on the pack, YYYY-MM-DD")
    a.add_argument("--price", type=float)
    a.add_argument("--opened", action="store_true")
    a.add_argument("--staple", action="store_true", help="add to the shopping list when it runs out")

    sub.add_parser("list")
    for name in ("eat", "bin"):
        p = sub.add_parser(name)
        p.add_argument("item_id", type=int)
        p.add_argument("--qty", type=float)
    sub.add_parser("digest")
    sub.add_parser("demo")

    args = parser.parse_args(argv)
    inv = Inventory(Store(args.db))

    if args.cmd == "add":
        item = inv.add(args.name, args.qty, args.unit, args.where, expires_on=args.expires, price=args.price, opened=args.opened, staple=args.staple)
        how = "from the label" if item["expiry_source"] == "label" else f"estimated for {item['category'].replace('_', ' ')}"
        print(f"Added #{item['id']} {item['name']}, use by {item['expires_on']} ({how})")
    elif args.cmd == "list":
        for i in inv.items():
            print(
                f"{MARK[i['status']]} #{i['id']:<3} {i['name']:<20} {i['quantity']:>6g} {i['unit']:<4} {i['location']:<8} {i['expires_on']} ({i['days_left']:+d}d)"
            )
    elif args.cmd in ("eat", "bin"):
        fn = inv.consume if args.cmd == "eat" else inv.discard
        item = fn(args.item_id, args.qty)
        print(f"{item['name']}: {item['quantity']:g} {item['unit']} left")
    elif args.cmd == "digest":
        print(daily_digest(inv))
    elif args.cmd == "demo":
        load_demo(inv)
        print(f"Loaded {len(inv.items())} sample items into {args.db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
