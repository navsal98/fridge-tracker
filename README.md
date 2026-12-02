# Fridge Tracker

[![CI](https://github.com/navsal98/fridge-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/navsal98/fridge-tracker/actions/workflows/ci.yml)

A small web app for the food at home. It shows what to eat first, suggests meals that use up food close to its date, keeps a shopping list that refills itself, and tracks how much gets thrown away. It runs on a laptop or a Raspberry Pi and works well on a phone by the fridge.

I built it because my partner and I kept finding spinach and yoghurt at the back of the fridge a week too late. The goal is simple: buy less, throw away less.

![Phone screenshots](docs/screenshots.png)

## Features

| Feature | How it works |
|---|---|
| **Eat first** | Items past their date, due today, or due within two days, most urgent first. Frozen food is excluded |
| **Smart expiry dates** | Uses the date on the pack if you enter it. Otherwise it guesses the category from the name ("chicken thighs" is poultry) and estimates a date from typical storage times for fridge, freezer or pantry |
| **Opened and frozen** | Marking milk as opened cuts its remaining life to 4 days. Moving chicken to the freezer resets it to about 9 months |
| **Meal ideas** | Ranks 16 everyday recipes by how many at-risk items they use, weighted by urgency, minus a penalty for each extra ingredient you'd need to buy |
| **Shopping list** | Items marked "re-buy when finished" are added automatically when they run out. You can add other items by hand |
| **Waste stats** | Share of food used up versus binned over the last 30 days, the value thrown away (from prices you entered) and the most-wasted categories |
| **Daily digest** | `fridge digest` prints a short morning summary, ready for a cron job or a phone notification |

## Quick start

```bash
pip install -e ".[dev]"
fridge demo                                  # load a week of sample groceries
uvicorn fridge_tracker.api:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000, or use your computer's local IP address from your phone on the same Wi-Fi.

Command line:

```bash
fridge add "Milk" --qty 1 --unit l --price 1.29 --staple
fridge add "Chicken breast" --qty 500 --unit g --expires 2026-12-04
fridge list
fridge eat 3            # ate item 3
fridge bin 7            # threw item 7 away
fridge digest
```

```
Fridge digest for Wed 02 Dec

Eat first:
  - Cucumber (1 pcs, fridge): past date, date 1 day(s) ago
  - Spinach (200 g, fridge): use today, date today
  - Chicken breast (500 g, fridge): use soon, date in 1 day(s)
  ...

Meal ideas:
  - Vegetable omelette (15 min): uses Eggs, Red pepper, Spinach, Feta cheese, need onion
  ...
```

Docker:

```bash
docker build -t fridge-tracker . && docker run -p 8000:8000 -v $(pwd)/data:/app/data fridge-tracker
```

## How it's built

```mermaid
flowchart LR
    UI[Phone web page<br/>vanilla JS] --> API[FastAPI<br/>JSON API]
    CLI[fridge CLI<br/>cron digest] --> INV
    API --> INV[Inventory<br/>add, open, freeze, eat, bin]
    INV --> SL[Shelf-life rules<br/>category x location x opened]
    INV --> R[Recipe ranking]
    INV --> DB[(SQLite<br/>items, events, shopping list)]
```

- **Events, not just state.** Every add, open, move, eat and bin is stored as an event, so waste stats come from what actually happened, partial use included. Binning 300 g of a 400 g punnet that cost 4.00 records 3.00 wasted.
- **Plain SQLite.** One file, no server, easy to back up or sync.
- **No build step.** The front end is a single HTML file with plain JavaScript, served by FastAPI.
- **Tested.** 23 tests cover category guessing, shelf-life rules, opening and freezing, partial use, waste value, the auto shopping list, recipe ranking, the API and the CLI. CI runs them on Python 3.10 and 3.12.

Storage times are conservative household estimates. A date printed on the pack always wins, and when in doubt, check the food.

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/items?location=` | Items at home with status and days left |
| `POST` | `/api/items` | Add an item (`name`, `quantity`, `unit`, `location`, optional `expires_on`, `price`, `staple`) |
| `POST` | `/api/items/{id}/consume` / `discard` | Eat or bin, optionally a partial `quantity` |
| `POST` | `/api/items/{id}/open` / `move` | Mark opened, or move to fridge, freezer or pantry |
| `GET` | `/api/use-first`, `/api/recipes`, `/api/stats`, `/api/digest` | The views behind the app |
| `GET`/`POST` | `/api/shopping` | Shopping list |
| `GET` | `/api/guess?name=` | Category and default shelf life for a name |

## Ideas for later

- Barcode scanning with the phone camera and Open Food Facts lookups
- Reading a supermarket receipt photo to add a whole shop at once
- A weekly meal plan built around what expires first
- Shared household use with a sync between phones

## License

MIT
