# LoadIQ — Video Talking Points

Bullet points only. Say it in your own words; don't read it.

Before recording: run `python seed.py` on a fresh database, set a real `EIA_API_KEY` in `.env`,
start the app, and close `.env` so it can't show up on screen.

---

## Part 1 — Sales pitch (4–5 min)

**The problem (~1 min)**
- Who: small and mid-size carriers, owner-operators, dispatchers.
- Loads come in fast from brokers and load boards, and you have minutes to accept.
- Hidden costs: deadhead miles, fuel that changes weekly, truck payment/insurance/maintenance, tolls.
- One money-losing load can erase the profit of several good ones. From my McLeod internship: carriers care about margin per mile, not just the rate.

**Live demo (~2.5 min)**
- Dashboard: loads analyzed, total profit, average margin, profit per mile.
- New Load: enter a load. Point out:
  - "Get Current EIA Price" pulls this week's published diesel price for the region.
  - Live estimate updates as you type.
  - Try bad input (letters in revenue) and show the friendly error.
- Save, then show the result page: Accept/Negotiate/Decline, break-even rate, expense breakdown.
- Load History: search and filter; edit a load (raise the rate) and watch it go from Unprofitable to Profitable.
- Compare: pick 3 loads; best profit/mile is highlighted.

**Security (~30 sec)**
- API keys stay on the server in environment variables, never in the code or the browser.
- Every input is checked twice (browser + server); the database is protected from SQL injection.
- If the fuel price service goes down, the app keeps working with a default price.

**Integrations (~30 sec)**
- Now: U.S. Energy Information Administration diesel prices.
- Future: mileage/routing API to fill miles automatically, toll estimates, load board import, CSV export, or connecting to a TMS.

**The close (~20 sec)**
- Seconds instead of a spreadsheet, current fuel prices, and a clear yes/no on every load.

---

## Part 2 — Technical tour (4–6 min)

**Diagram (`docs/architecture.svg`) — n-tier (~1 min)**
- Presentation: templates + CSS + main.js run in the browser.
- Application: Flask in `app.py`; logic split into `validation.py`, `calculator.py`, `diesel_api.py`.
- Data: `database.py` + `loadiq.db`.
- External: EIA API, called only from the server.
- Why split into files: each file has one job, so it's easier to test and explain.

**Trace one feature: "Calculate and Save Load" (~2 min)**
1. `load_form.html`: the `field()` macro puts `data-min`, `data-max` and `data-required` on each input.
2. `main.js` → submit listener → `validateField()` on every input; `preventDefault()` stops the submit if anything is wrong.
3. Browser sends POST `/loads/new` → `new_load()` in `app.py`.
4. `validate_load_form(request.form)` → returns `(data, errors)`; if errors exist, the form re-renders with status 400 and messages.
5. `db.create_load(data)` → INSERT with `:name` placeholders → returns the new id.
6. `redirect()` to `/loads/<id>` (the Post/Redirect/Get pattern, so refreshing doesn't save twice).
7. `load_detail()` → `db.get_load()` SELECT → `with_results()` → `calculate_load()` does the math.
8. `load_detail.html` renders KPIs, the decision banner, and the breakdown bar.
- Point out: calculated values aren't stored, they're recalculated from inputs, so they can't get out of sync after an edit.

**Integration — `diesel_api.py` (~1 min)**
- Sends: `api_key`, `frequency=weekly`, series id `EMD_EPD2D_PTE_<region>_DPG`, sort newest first, `length=1`.
- Gets back: JSON `response.data[0].value` = $/gal and `period` = week.
- `timeout=6`, `raise_for_status()`, try/except → `_fallback_price()`.
- Cache: good answers for 1 hour (EIA updates weekly), failures retried after 5 minutes.
- JS → `/api/diesel-price` → Flask → EIA. The key never reaches the browser.

**Environment variables (~45 sec)**
- Show `.env.example` (NOT `.env`).
- `load_dotenv()` at the top of `app.py` → `os.environ.get("SECRET_KEY")`, `os.environ.get("EIA_API_KEY")`.
- `.gitignore` lists `.env`. Why: anyone can read a public repo, and a leaked key can be abused.

**Security choices (~45 sec)**
- `validation.py`: required fields, numeric parsing, min/max ranges, max length, blocks `nan`/`inf`.
- Parameterized SQL in `database.py`.
- Jinja auto-escaping; delete only via POST + confirm.
- `errorhandler(404/500)`; debug mode only with `FLASK_DEBUG=1`.
