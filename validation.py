"""
APPLICATION TIER - validation.py

Server-side validation. JavaScript checks the form in the browser first,
but anyone can turn JavaScript off or send a request directly, so the
server ALWAYS checks again before anything is calculated or saved.
"""
import math

from diesel_api import REGIONS

# name: (label, max length)
TEXT_FIELDS = {
    "load_number": ("Load number", 20),
    "customer": ("Customer", 60),
    "origin": ("Origin", 60),
    "destination": ("Destination", 60),
}

# name: (label, minimum, maximum, required, must be greater than minimum?)
NUMBER_FIELDS = {
    "revenue":           ("Load revenue",              0, 1_000_000, True,  True),
    "loaded_miles":      ("Loaded miles",              0, 5_000,     True,  True),
    "empty_miles":       ("Empty miles",               0, 2_000,     False, False),
    "mpg":               ("Fuel efficiency",           2, 15,        True,  False),
    "fuel_price":        ("Diesel price",              1, 10,        True,  False),
    "driver_pay_rate":   ("Driver pay per mile",       0, 3,         True,  False),
    "overhead_per_mile": ("Truck & overhead per mile", 0, 5,         True,  False),
    "tolls":             ("Tolls",                     0, 5_000,     False, False),
    "other_expenses":    ("Other expenses",            0, 25_000,    False, False),
}


def validate_load_form(form):
    """
    Check every field from the submitted form.
    Returns (clean_data, errors). If errors is empty the data is safe to use.
    """
    data = {}
    errors = {}

    for name, (label, max_length) in TEXT_FIELDS.items():
        value = form.get(name, "").strip()
        if not value:
            errors[name] = f"{label} is required."
        elif len(value) > max_length:
            errors[name] = f"{label} must be {max_length} characters or less."
        data[name] = value

    for name, (label, minimum, maximum, required, exclusive_min) in NUMBER_FIELDS.items():
        raw = form.get(name, "").strip().replace("$", "").replace(",", "")
        data[name] = 0.0

        if raw == "":
            if required:
                errors[name] = f"{label} is required."
            continue

        try:
            number = float(raw)
        except ValueError:
            errors[name] = f"{label} must be a number."
            continue

        if not math.isfinite(number):  # blocks "nan" and "inf"
            errors[name] = f"{label} must be a number."
        elif exclusive_min and number <= minimum:
            errors[name] = f"{label} must be greater than {minimum:,}."
        elif number < minimum or number > maximum:
            errors[name] = f"{label} must be between {minimum:,} and {maximum:,}."
        data[name] = number

    region = form.get("fuel_region", "NUS")
    data["fuel_region"] = region if region in REGIONS else "NUS"

    source = form.get("fuel_price_source", "").strip()[:80]
    data["fuel_price_source"] = source or "Manual entry"

    return data, errors
