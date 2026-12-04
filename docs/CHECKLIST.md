# LoadIQ — Minimum Technical Requirements Checklist

## Presentation Tier (Client Side)
- [x] HTML pages built with Flask/Jinja templates using a shared base layout — `templates/base.html`, every page uses `{% extends "base.html" %}`
- [x] Custom CSS with a consistent color scheme and typography — `static/css/style.css` (no framework; CSS variables for black/navy/blue/yellow palette)
- [x] JavaScript used in a meaningful way — `static/js/main.js`: client-side validation (same rules as the server), live profit estimate and target rate, diesel price by region, compare selection, delete confirmation
- [x] Usable on a computer and a phone — responsive breakpoints at 1000px, 900px and 640px

## Application Tier (Server Side)
- [x] Flask app with at least three routes, one accepting POST — 8 routes; POST on `/loads/new`, `/loads/<id>/edit`, `/loads/<id>/delete`
- [x] Business logic in Python — `calculator.py` (costs, estimated net profit, margin, per-mile figures, target rate, Accept/Negotiate/Decline decision, dashboard summary and chart data)
- [x] Input validation and error handling with friendly messages — `validation.py`, flash messages, field-level errors, 404/500 pages, API fallback, sanitized API error logs

## Data Tier
- [x] Data saved and loaded between sessions using SQLite — `database.py`, `loadiq.db`

## Configuration and Security
- [x] Secrets loaded from environment variables — `SECRET_KEY`, `EIA_API_KEY` via `python-dotenv`
- [x] `.env` used locally and listed in `.gitignore`
- [x] `.env.example` with placeholder values
- [x] No external service calls from JavaScript — JS calls `/api/diesel-price` on Flask; Flask calls EIA

## Integration
- [x] Integration with an outside service — U.S. EIA Open Data API (weekly retail diesel prices)

## GitHub Repository and Documentation
- [x] New GitHub repository created for this project — https://github.com/LeviWaters/LoadIQ
- [x] Repository is public
- [x] README.md: what the app does, install/run steps, environment variables

## Bonus
- [x] Database (+5): SQLite with create (`create_load`), read (`get_load`, `get_all_loads`, `get_loads_by_ids`), update (`update_load`), and delete (`delete_load`)
- [x] Third-party API other than AI (+5): EIA API, key stored in `EIA_API_KEY`

## Testing
- [x] 24 automated tests pass (`python -m unittest -v`): calculations, status boundaries, target rate, validation, database CRUD, EIA success/failure, key never logged or sent to the browser, routes
