"""
Fills the database with fictional sample loads for demos.
Run once:  python seed.py
All customers and load numbers are made up. Diesel prices are the EIA
weekly retail prices for the week of 2026-11-30, by region.
"""
from app import app
import database as db
from diesel_api import REGIONS

PRICE_WEEK = "2026-11-30"

SAMPLE_LOADS = [
    # load #,    customer,                   origin,            destination,        revenue, loaded, empty, mpg, region, fuel,  pay,  truck, tolls, other
    ("LQ-10421", "Piedmont Paper Products",  "Greensboro, NC",  "Atlanta, GA",       1060,   325,    40,   6.8, "R10", 5.449, 0.65, 0.75,  0,     75),
    ("LQ-10422", "Harbor Point Foods",       "Savannah, GA",    "Charlotte, NC",      730,   250,    85,   6.5, "R10", 5.449, 0.65, 0.75,  0,     0),
    ("LQ-10423", "Summit Building Supply",   "Nashville, TN",   "Columbus, OH",      1290,   380,    20,   6.6, "R20", 5.388, 0.62, 0.75,  18,    50),
    ("LQ-10424", "Lakeshore Beverage Co.",   "Chicago, IL",     "Pittsburgh, PA",    1410,   460,   110,   6.2, "R20", 5.388, 0.65, 0.75,  64,    0),
    ("LQ-10425", "Blue Ridge Furniture",     "Hickory, NC",     "Richmond, VA",       860,   280,    30,   6.9, "R10", 5.449, 0.60, 0.75,  0,     0),
    ("LQ-10426", "Gulfport Chemical Supply", "Houston, TX",     "Memphis, TN",       1880,   565,    60,   6.4, "R30", 5.104, 0.65, 0.75,  0,     120),
    ("LQ-10427", "Evergreen Garden Centers", "Portland, OR",    "Boise, ID",         1300,   430,   140,   6.1, "R50", 6.501, 0.68, 0.75,  0,     0),
    ("LQ-10428", "Northfield Auto Parts",    "Detroit, MI",     "Indianapolis, IN",   780,   285,    35,   6.7, "R20", 5.388, 0.62, 0.75,  12,    0),
]

FIELDS = ["load_number", "customer", "origin", "destination", "revenue", "loaded_miles",
          "empty_miles", "mpg", "fuel_region", "fuel_price", "driver_pay_rate",
          "overhead_per_mile", "tolls", "other_expenses"]

if __name__ == "__main__":
    with app.app_context():
        if db.get_all_loads():
            print("Database already has loads - nothing added.")
        else:
            for row in SAMPLE_LOADS:
                data = dict(zip(FIELDS, row))
                region_name = REGIONS[data["fuel_region"]]
                data["fuel_price_source"] = f"EIA weekly - {region_name} - week of {PRICE_WEEK}"
                db.create_load(data)
            print(f"Added {len(SAMPLE_LOADS)} sample loads.")
