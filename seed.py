"""
Fills the database with fictional sample loads for demos.
Run once:  python seed.py
All customers and load numbers are made up.
"""
from app import app
import database as db

SAMPLE_LOADS = [
    # load #,    customer,                   origin,            destination,        revenue, loaded, empty, mpg, fuel,  pay,  truck, tolls, other
    ("LQ-10421", "Piedmont Paper Products",  "Greensboro, NC",  "Atlanta, GA",        950,   325,    40,   6.8, 3.72, 0.65, 0.75,  0,     75),
    ("LQ-10422", "Harbor Point Foods",       "Savannah, GA",    "Charlotte, NC",      640,   250,    85,   6.5, 3.72, 0.65, 0.75,  0,     0),
    ("LQ-10423", "Summit Building Supply",   "Nashville, TN",   "Columbus, OH",      1150,   380,    20,   6.6, 3.68, 0.62, 0.75,  18,    50),
    ("LQ-10424", "Lakeshore Beverage Co.",   "Chicago, IL",     "Pittsburgh, PA",    1250,   460,   110,   6.2, 3.68, 0.65, 0.75,  64,    0),
    ("LQ-10425", "Blue Ridge Furniture",     "Hickory, NC",     "Richmond, VA",       760,   280,    30,   6.9, 3.79, 0.60, 0.75,  0,     0),
    ("LQ-10426", "Gulfport Chemical Supply", "Houston, TX",     "Memphis, TN",       1690,   565,    60,   6.4, 3.55, 0.65, 0.75,  0,     120),
    ("LQ-10427", "Evergreen Garden Centers", "Portland, OR",    "Boise, ID",         1120,   430,   140,   6.1, 4.35, 0.68, 0.75,  0,     0),
    ("LQ-10428", "Northfield Auto Parts",    "Detroit, MI",     "Indianapolis, IN",   690,   285,    35,   6.7, 3.68, 0.62, 0.75,  12,    0),
]

FIELDS = ["load_number", "customer", "origin", "destination", "revenue", "loaded_miles",
          "empty_miles", "mpg", "fuel_price", "driver_pay_rate", "overhead_per_mile",
          "tolls", "other_expenses"]

if __name__ == "__main__":
    with app.app_context():
        if db.get_all_loads():
            print("Database already has loads - nothing added.")
        else:
            for row in SAMPLE_LOADS:
                data = dict(zip(FIELDS, row))
                data["fuel_region"] = "NUS"
                data["fuel_price_source"] = "Sample data"
                db.create_load(data)
            print(f"Added {len(SAMPLE_LOADS)} sample loads.")
