"""
APPLICATION TIER - app.py

The Flask web server. Each @app.route function receives a request from the
browser, uses the other modules to do the work, and sends back a page.

    browser  ->  route in app.py  ->  validation.py / calculator.py
                                  ->  database.py (SQLite)
                                  ->  diesel_api.py (EIA API)
             <-  HTML page rendered from templates/
"""
import os
import secrets

from dotenv import load_dotenv
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, url_for

import database as db
from calculator import TARGET_MARGIN, expense_breakdown, summarize, with_results
from diesel_api import REGIONS, get_diesel_price
from validation import validate_load_form

# Read the .env file and put its values into environment variables.
load_dotenv()

app = Flask(__name__)

# Secrets come from environment variables, never from the code itself.
secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    print("[LoadIQ] SECRET_KEY not set - using a temporary key. Add one to .env.")
    secret_key = secrets.token_hex(32)
app.config["SECRET_KEY"] = secret_key
app.config["DATABASE"] = os.environ.get(
    "DATABASE_PATH", os.path.join(app.root_path, "loadiq.db")
)

app.teardown_appcontext(db.close_db)
with app.app_context():
    db.init_db()


# ---------- Template helpers ----------
@app.template_filter("money")
def money(value):
    """Format a number as dollars: 1234.5 -> $1,234.50 and -20 -> -$20.00"""
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.2f}"


@app.template_filter("plain_number")
def plain_number(value):
    """Show saved numbers in form fields without extra zeros: 950.0 -> 950, 3.720 -> 3.72"""
    if isinstance(value, float):
        return f"{value:.3f}".rstrip("0").rstrip(".")
    return value


@app.context_processor
def inject_globals():
    """Values every template can use (the diesel price in the top bar)."""
    return {"nav_diesel": get_diesel_price("NUS"), "target_margin": TARGET_MARGIN}


# Default values for a brand-new load form.
def blank_form():
    diesel = get_diesel_price("NUS")
    return {
        "load_number": "", "customer": "", "origin": "", "destination": "",
        "revenue": "", "loaded_miles": "", "empty_miles": "0", "mpg": "6.5",
        "fuel_price": diesel["price"], "fuel_region": "NUS",
        "fuel_price_source": price_source_label(diesel),
        "driver_pay_rate": "0.65", "overhead_per_mile": "0.75", "tolls": "0", "other_expenses": "0",
    }


def price_source_label(diesel):
    if diesel["live"]:
        return f"EIA weekly - {diesel['region_name']} - week of {diesel['period']}"
    return diesel["source"]


# ---------- Pages ----------
@app.route("/")
def dashboard():
    loads = [with_results(load) for load in db.get_all_loads()]
    return render_template("dashboard.html", summary=summarize(loads), recent=loads[:8])


@app.route("/loads")
def load_history():
    loads = [with_results(load) for load in db.get_all_loads()]

    # Optional filters from the URL, e.g. /loads?status=Profitable&q=atlanta
    status = request.args.get("status", "")
    search = request.args.get("q", "").strip().lower()
    if status:
        loads = [load for load in loads if load["status"] == status]
    if search:
        loads = [
            load for load in loads
            if search in f"{load['load_number']} {load['customer']} "
                         f"{load['origin']} {load['destination']}".lower()
        ]
    return render_template("loads.html", loads=loads, status=status, search=search)


@app.route("/loads/new", methods=["GET", "POST"])
def new_load():
    if request.method == "POST":
        data, errors = validate_load_form(request.form)
        if errors:
            flash("Please correct the highlighted fields.", "error")
            return render_template("load_form.html", form=request.form, errors=errors,
                                   regions=REGIONS, mode="new"), 400
        load_id = db.create_load(data)
        flash(f"Load {data['load_number']} saved.", "success")
        return redirect(url_for("load_detail", load_id=load_id))

    return render_template("load_form.html", form=blank_form(), errors={},
                           regions=REGIONS, mode="new")


@app.route("/loads/<int:load_id>")
def load_detail(load_id):
    load = db.get_load(load_id)
    if load is None:
        abort(404)
    load = with_results(load)
    return render_template("load_detail.html", load=load,
                           breakdown=expense_breakdown(load, load),
                           region_name=REGIONS.get(load["fuel_region"], "U.S. Average"))


@app.route("/loads/<int:load_id>/edit", methods=["GET", "POST"])
def edit_load(load_id):
    load = db.get_load(load_id)
    if load is None:
        abort(404)

    if request.method == "POST":
        data, errors = validate_load_form(request.form)
        if errors:
            flash("Please correct the highlighted fields.", "error")
            return render_template("load_form.html", form=request.form, errors=errors,
                                   regions=REGIONS, mode="edit", load_id=load_id), 400
        db.update_load(load_id, data)
        flash(f"Load {data['load_number']} updated.", "success")
        return redirect(url_for("load_detail", load_id=load_id))

    return render_template("load_form.html", form=load, errors={},
                           regions=REGIONS, mode="edit", load_id=load_id)


@app.route("/loads/<int:load_id>/delete", methods=["POST"])
def remove_load(load_id):
    load = db.get_load(load_id)
    if load is None:
        abort(404)
    db.delete_load(load_id)
    flash(f"Load {load['load_number']} deleted.", "success")
    return redirect(url_for("load_history"))


@app.route("/compare")
def compare():
    # /compare?ids=3&ids=5 -> ["3", "5"] -> [3, 5]
    try:
        ids = [int(value) for value in request.args.getlist("ids")]
    except ValueError:
        ids = []
    ids = list(dict.fromkeys(ids))  # remove duplicates, keep order

    if not 2 <= len(ids) <= 4:
        flash("Select between 2 and 4 loads to compare.", "error")
        return redirect(url_for("load_history"))

    loads = [with_results(load) for load in db.get_loads_by_ids(ids)]
    if len(loads) < 2:
        flash("Some of those loads no longer exist.", "error")
        return redirect(url_for("load_history"))

    for load in loads:
        load["breakdown"] = expense_breakdown(load, load)

    best_id = max(loads, key=lambda load: load["profit_per_mile"])["id"]
    return render_template("compare.html", loads=loads, best_id=best_id)


# ---------- JSON endpoint used by JavaScript ----------
@app.route("/api/diesel-price")
def api_diesel_price():
    """The browser calls this; Flask calls EIA. The API key never leaves the server."""
    region = request.args.get("region", "NUS")
    if region not in REGIONS:
        return jsonify({"error": "Unknown region."}), 400
    diesel = get_diesel_price(region)
    return jsonify({**diesel, "label": price_source_label(diesel)})


# ---------- Friendly error pages ----------
@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404,
                           message="That page or load could not be found."), 404


@app.errorhandler(500)
def server_error(error):
    return render_template("error.html", code=500,
                           message="Something went wrong on our side. Please try again."), 500


if __name__ == "__main__":
    # Debug mode is only on if FLASK_DEBUG=1 is set in .env (never in production).
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
