"""
APPLICATION TIER - validation.py

Server-side validation. JavaScript checks the form in the browser first,
but anyone can turn JavaScript off or send a request directly, so the
server ALWAYS checks again before anything is calculated or saved.

The rules below are the ONE place field rules are defined. The form template
copies them into data-* attributes, and main.js reads those attributes, so
the browser and the server always check the same things in the same way.
"""
import re

from diesel_api import REGIONS

TEXT_FIELDS = {
    "load_number": {"label": "Load number", "max_length": 20},
    "customer":    {"label": "Customer",    "max_length": 60},
    "origin":      {"label": "Origin",      "max_length": 60},
    "destination": {"label": "Destination", "max_length": 60},
}

# min_exclusive=True means the value must be GREATER than min (not equal).
NUMBER_FIELDS = {
    "revenue":           {"label": "Load revenue",           "min": 0, "max": 1_000_000, "required": True,  "min_exclusive": True},
    "loaded_miles":      {"label": "Loaded miles",           "min": 0, "max": 5_000,     "required": True,  "min_exclusive": True},
    "empty_miles":       {"label": "Empty (deadhead) miles", "min": 0, "max": 2_000,     "required": False, "min_exclusive": False},
    "mpg":               {"label": "Truck fuel efficiency",  "min": 2, "max": 15,        "required": True,  "min_exclusive": False},
    "fuel_price":        {"label": "Diesel price",           "min": 1, "max": 10,        "required": True,  "min_exclusive": False},
    "driver_pay_rate":   {"label": "Driver pay",             "min": 0, "max": 3,         "required": True,  "min_exclusive": False},
    "overhead_per_mile": {"label": "Truck & overhead",       "min": 0, "max": 5,         "required": True,  "min_exclusive": False},
    "tolls":             {"label": "Tolls",                  "min": 0, "max": 5_000,     "required": False, "min_exclusive": False},
    "other_expenses":    {"label": "Other expenses",         "min": 0, "max": 25_000,    "required": False, "min_exclusive": False},
}

# What counts as a number: optional minus sign, digits, optional decimal part.
# Examples that pass: 1050  1050.5  .5  -3   Examples that fail: 1e3  abc  nan  inf
# main.js uses the exact same pattern.
NUMBER_PATTERN = re.compile(r"-?(\d+(\.\d*)?|\.\d+)")


def clean_number_text(text):
    """Remove spaces, dollar signs and commas: ' $1,050 ' -> '1050'."""
    return text.strip().replace("$", "").replace(",", "")


def check_number(raw, rule):
    """Return an error message for one number field, or "" if it is valid."""
    label = rule["label"]
    if raw == "":
        return f"{label} is required." if rule["required"] else ""
    if not NUMBER_PATTERN.fullmatch(raw):
        return f"{label} must be a number."
    number = float(raw)
    if rule["min_exclusive"] and number <= rule["min"]:
        return f"{label} must be greater than {rule['min']:,}."
    if number < rule["min"] or number > rule["max"]:
        return f"{label} must be between {rule['min']:,} and {rule['max']:,}."
    return ""


def validate_load_form(form):
    """
    Check every field from the submitted form.
    Returns (clean_data, errors). If errors is empty the data is safe to use.
    """
    data = {}
    errors = {}

    for name, rule in TEXT_FIELDS.items():
        value = form.get(name, "").strip()
        if not value:
            errors[name] = f"{rule['label']} is required."
        elif len(value) > rule["max_length"]:
            errors[name] = f"{rule['label']} must be {rule['max_length']} characters or less."
        data[name] = value

    for name, rule in NUMBER_FIELDS.items():
        raw = clean_number_text(form.get(name, ""))
        message = check_number(raw, rule)
        if message:
            errors[name] = message
        # Blank optional fields count as 0.
        data[name] = float(raw) if raw and not message else 0.0

    region = form.get("fuel_region", "NUS")
    data["fuel_region"] = region if region in REGIONS else "NUS"

    return data, errors
