# LoadIQ — Load Profitability Calculator

LoadIQ helps trucking companies decide **whether a freight load is worth accepting before they commit to it**.
A dispatcher enters the rate, miles and operating costs; LoadIQ pulls the current published diesel price,
calculates every cost, and returns a clear **Accept / Negotiate / Decline** recommendation.

> Inspired by my internship at McLeod Software. LoadIQ is an independent student project. It uses only
> fictional data and does not connect to any McLeod system.

## The problem

Carriers are offered loads all day by brokers and shippers. A rate that *looks* good can lose money once
fuel, deadhead (empty) miles, driver pay, truck costs and tolls are counted. Dispatchers often do this math
in their heads or in a spreadsheet with an out-of-date fuel price. One bad load can wipe out the profit of
several good ones.

## What it does

| Feature | Details |
|---|---|
| Load calculator | Revenue, loaded + empty miles, MPG, diesel price, driver pay/mile, truck & overhead/mile, tolls, other expenses |
| Live diesel price | Weekly retail diesel price from the **U.S. EIA Open Data API**, national or by region (East Coast, Midwest, Gulf Coast, Rocky Mountain, West Coast) |
| Results | Fuel cost, total expenses, net profit, profit margin, revenue/cost/profit per mile |
| Decision | **Profitable** (margin ≥ 10%) → Accept, **Low Margin** (0–10%) → Negotiate, **Unprofitable** (< 0%) → Decline, with break-even rate |
| Expense breakdown | Stacked bar and table showing each cost's share |
| Load history | Saved in SQLite: create, view, edit, delete, search and filter by status |
| Compare | Pick 2–4 loads and see them side by side; the best profit/mile is highlighted |
| Dashboard | Totals, average margin, average profit per mile and recent loads |

## Architecture

![LoadIQ architecture](docs/architecture.svg)

| Tier | Files | Role |
|---|---|---|
| Presentation | `templates/`, `static/css/style.css`, `static/js/main.js` | Pages, styling, client-side validation, live estimate |
| Application | `app.py`, `validation.py`, `calculator.py`, `diesel_api.py` | Routes, server-side validation, business logic, API integration |
| Data | `database.py`, `loadiq.db` | SQLite storage with parameterized queries |
| External | U.S. EIA API v2 | Weekly retail diesel price ($/gal) |

## Install and run

Requires Python 3.10+.

```powershell
git clone <your-repo-url>
cd LoadIQ
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env         # macOS/Linux: cp .env.example .env
```

Edit `.env` and fill in the values (see below). Then:

```powershell
python seed.py    # optional: adds 8 fictional sample loads
python app.py
```

Open http://127.0.0.1:5000

## Environment variables

| Variable | Required | Purpose |
|---|---|---|
| `SECRET_KEY` | Yes | Signs Flask session cookies (used for flash messages). Generate with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `EIA_API_KEY` | Yes, for live prices | Free key from https://www.eia.gov/opendata/register.php. Without it the app still works using `DEFAULT_DIESEL_PRICE` |
| `DEFAULT_DIESEL_PRICE` | No | Fallback $/gal if EIA is unavailable (default 5.50) |
| `FLASK_DEBUG` | No | `1` for development error pages, `0` otherwise |
| `DATABASE_PATH` | No | Custom path for the SQLite file (default `loadiq.db` next to `app.py`) |

`.env` is listed in `.gitignore` and must never be committed. `.env.example` shows the names with placeholder values.

## Routes

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Dashboard |
| GET | `/loads` | Load history (`?q=` search, `?status=` filter) |
| GET, POST | `/loads/new` | New load form / save new load |
| GET | `/loads/<id>` | Results for one load |
| GET, POST | `/loads/<id>/edit` | Edit form / save changes |
| POST | `/loads/<id>/delete` | Delete a load |
| GET | `/compare?ids=1&ids=2` | Compare 2–4 loads |
| GET | `/api/diesel-price?region=NUS` | JSON diesel price (called by the form's JavaScript) |

## Security

- Secrets load from environment variables via `python-dotenv`; none are in the code or repository.
- The EIA API is called **only by the Flask server**. The browser calls `/api/diesel-price` on our own server, so the API key is never sent to the browser.
- Every form field is validated twice: in JavaScript for quick feedback, and in `validation.py` on the server (types, required fields, min/max ranges, text length, `nan`/`inf` blocked).
- All SQL uses parameter placeholders to prevent SQL injection.
- Jinja auto-escapes all output, which prevents script injection from text fields.
- Deleting requires a POST request plus a confirmation prompt.
- Friendly 404/500 pages; the external API has a timeout, a cache, and a fallback price so an outage never crashes the app.
- Debug mode is off unless `FLASK_DEBUG=1`.

## Project structure

```
LoadIQ/
├── app.py              Flask routes (application tier)
├── calculator.py       Profit calculations and decision rules
├── validation.py       Server-side form validation
├── diesel_api.py       EIA diesel price integration
├── database.py         SQLite access (data tier)
├── seed.py             Fictional sample data
├── templates/          Jinja templates (base.html + pages)
├── static/css/         style.css
├── static/js/          main.js
├── docs/               architecture.svg, CHECKLIST.md, PRESENTATION_NOTES.md
├── requirements.txt
├── .env.example
└── .gitignore
```
