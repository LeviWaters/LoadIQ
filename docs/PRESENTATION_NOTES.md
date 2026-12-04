# LoadIQ — Video Talking Points

Bullet points only. Say it in your own words; don't read it.

Before recording: stop the app, delete `loadiq.db`, run `python seed.py`, make sure `.env` has your real
`EIA_API_KEY`, start the app, check the top bar shows a price with a week date (not "default"),
and close `.env` so it can't show up on screen.

---

## Part 1 — Sales pitch (4–5 min)

**The problem (~1 min)**
- Who: small and mid-size carriers, owner-operators, dispatchers.
- Loads come in fast from brokers and load boards, and you have minutes to accept.
- Hidden costs: deadhead miles, fuel that changes weekly, truck payment/insurance/maintenance, tolls.
- One money-losing load can erase the profit of several good ones. From my McLeod internship: carriers care about margin per mile, not just the rate.

**Live demo (~2.5 min)**
- Dashboard: estimated total net profit, overall profit margin, overall profit per mile.
  - Distribution chart: how many loads are Profitable / Low Margin / Unprofitable.
  - Net profit by load chart: losses stick out to the left of the zero line.
- New Load: enter a load. Point out:
  - Picking a region loads this week's published EIA diesel price for that region.
  - Live estimate and **target rate** update as you type: "ask for at least $X".
  - Try bad input (letters in revenue) and show the friendly error.
- Save, then show the result page: recommendation, **Target Rate Calculator** (break-even, target rate, per loaded mile, how much to raise the rate), expense breakdown.
- Good example: LQ-10427 Portland → Boise loses money (West Coast diesel + 140 empty miles); the target rate says exactly what to counter-offer.
- Load History: search and filter; edit a load's rate up to the target and watch it become Profitable.
- Compare: pick 3 loads; best profit/mile is highlighted.
- Say clearly: these are **estimates before the trip**, a fast first check, not final accounting.

**Security (~30 sec)**
- API keys stay on the server in environment variables, never in the code, the browser, or the logs.
- Every input is checked twice (browser + server) with the same rules; the database is protected from SQL injection.
- If the fuel price service goes down, the app keeps working with a default price.

**Integrations (~30 sec)**
- Now: U.S. Energy Information Administration diesel prices.
- Future: mileage/routing API to fill miles automatically, toll estimates, load board import, CSV export, or connecting to a TMS.

**The close (~20 sec)**
- Seconds instead of a spreadsheet, current fuel prices, a clear yes/no, and the rate to counter-offer.

---

## Part 2 — Technical tour (4–6 min)

**Diagram (`docs/architecture.svg`) — n-tier (~1 min)**
- Presentation: templates + CSS + main.js run in the browser.
- Application: Flask in `app.py`; logic split into `validation.py`, `calculator.py`, `diesel_api.py`.
- Data: `database.py` + `loadiq.db`.
- External: EIA API, called only from the server.
- Why split into files: each file has one job, so it's easier to test and explain.

**Trace one feature: "Calculate and Save Load" (~2 min)**
1. `validation.py` defines each field's rules once (`NUMBER_FIELDS`, `TEXT_FIELDS`).
2. `load_form.html`: the `field()` macro copies those rules into `data-min`, `data-max`, `data-required` attributes.
3. `main.js` → submit listener → `checkField()` reads the same rules; `preventDefault()` stops the submit if anything is wrong.
4. Browser sends POST `/loads/new` → `new_load()` in `app.py`.
5. `validate_load_form(request.form)` → `(data, errors)`; errors re-render the form with status 400.
6. `describe_price_source()` — the server decides if the price is EIA or a manual entry (never trusts the browser).
7. `db.create_load(data)` → INSERT with `:name` placeholders → returns the new id.
8. `redirect()` to `/loads/<id>` (Post/Redirect/Get, so refreshing doesn't save twice).
9. `load_detail()` → `db.get_load()` SELECT → `with_results()` → `calculate_load()` does the math.
10. `load_detail.html` renders KPIs, the decision, the target rate and the breakdown bar.
- Calculated values aren't stored, they're recalculated from inputs, so they can't get out of sync after an edit.

**Business logic highlights — `calculator.py` (~45 sec)**
- `get_decision()`: loss → Unprofitable; margin 10% or more → Profitable; otherwise (0% to under 10%) → Low Margin.
- Values are rounded to what the screen shows *before* deciding, so the badge always matches the numbers.
- `target_rate()`: if profit must be 10% of revenue, expenses are 90% → rate = expenses ÷ 0.90, rounded **up** to the cent.

**Integration — `diesel_api.py` (~1 min)**
- Sends: `api_key`, `frequency=weekly`, series id `EMD_EPD2D_PTE_<region>_DPG`, newest first, `length=1`.
- Gets back: JSON `response.data[0].value` = $/gal and `period` = week.
- `timeout=6`, `raise_for_status()`, try/except → `_fallback_price()`.
- `safe_error_message()`: request errors contain the URL *with the key*, so only the error type and status code are printed.
- Cache: good answers for 1 hour (EIA updates weekly), failures retried after 5 minutes.
- JS → `/api/diesel-price` → Flask → EIA. `latestPriceRequest` counter ignores slow, out-of-date answers when the region changes quickly; Save is disabled while a price loads.

**Environment variables (~45 sec)**
- Show `.env.example` (NOT `.env`).
- `load_dotenv()` at the top of `app.py` → `os.environ.get("SECRET_KEY")`, `os.environ.get("EIA_API_KEY")`.
- `.gitignore` lists `.env`. Why: anyone can read a public repo, and a leaked key can be abused.

**Security choices and testing (~45 sec)**
- One set of validation rules for browser and server: required fields, number format, min/max, text length.
- Parameterized SQL in `database.py`; Jinja auto-escaping; delete only via POST + confirm.
- `errorhandler(404/500)`; debug mode only with `FLASK_DEBUG=1`.
- Run `python -m unittest -v` on screen: 24 tests, including "API key never appears in logs or the browser".
