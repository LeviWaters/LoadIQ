"""
APPLICATION TIER - calculator.py

The business logic of LoadIQ. These functions take the numbers a dispatcher
enters and decide whether the load is worth hauling.
"""

# A load must keep at least this much of its revenue as profit to be
# called "Profitable". Between 0% and this number it is "Low Margin".
TARGET_MARGIN = 10.0


def calculate_load(load):
    """
    Take a dict of load inputs and return a dict of calculated results.

    Formulas:
        total miles     = loaded miles + empty (deadhead) miles
        fuel gallons    = total miles / truck MPG
        fuel cost       = fuel gallons x diesel price per gallon
        driver cost     = total miles x driver pay per mile
        truck cost      = total miles x truck & overhead cost per mile
        total expenses  = fuel + driver + truck + tolls + other expenses
        net profit      = revenue - total expenses
        profit margin   = net profit / revenue x 100
        profit per mile = net profit / total miles
    """
    revenue = load["revenue"]
    total_miles = load["loaded_miles"] + load["empty_miles"]

    fuel_gallons = total_miles / load["mpg"]
    fuel_cost = fuel_gallons * load["fuel_price"]
    driver_cost = total_miles * load["driver_pay_rate"]
    overhead_cost = total_miles * load["overhead_per_mile"]
    tolls = load["tolls"]
    other = load["other_expenses"]

    total_expenses = fuel_cost + driver_cost + overhead_cost + tolls + other
    net_profit = revenue - total_expenses
    profit_margin = net_profit / revenue * 100
    status, recommendation = get_decision(profit_margin)

    return {
        "total_miles": total_miles,
        "fuel_gallons": round(fuel_gallons, 1),
        "fuel_cost": round(fuel_cost, 2),
        "driver_cost": round(driver_cost, 2),
        "overhead_cost": round(overhead_cost, 2),
        "total_expenses": round(total_expenses, 2),
        "net_profit": round(net_profit, 2),
        "profit_margin": round(profit_margin, 1),
        "revenue_per_mile": round(revenue / total_miles, 2),
        "cost_per_mile": round(total_expenses / total_miles, 2),
        "profit_per_mile": round(net_profit / total_miles, 2),
        "status": status,
        "recommendation": recommendation,
    }


def get_decision(profit_margin):
    """Turn a profit margin into a status label and a recommendation."""
    if profit_margin >= TARGET_MARGIN:
        return "Profitable", "Accept"
    if profit_margin >= 0:
        return "Low Margin", "Negotiate rate"
    return "Unprofitable", "Decline"


def expense_breakdown(load, results):
    """
    Build the rows for the expense breakdown chart and table.
    Each row has the dollar amount, cost per mile and share of total expenses.
    """
    items = [
        ("Fuel", "fuel", results["fuel_cost"]),
        ("Driver pay", "driver", results["driver_cost"]),
        ("Truck & overhead", "truck", results["overhead_cost"]),
        ("Tolls", "tolls", load["tolls"]),
        ("Other expenses", "other", load["other_expenses"]),
    ]
    total = results["total_expenses"] or 1  # avoid dividing by zero
    rows = []
    for label, key, amount in items:
        rows.append({
            "label": label,
            "key": key,
            "amount": amount,
            "per_mile": amount / results["total_miles"],
            "percent": amount / total * 100,
        })
    return rows


def with_results(load):
    """Return a copy of a saved load with its calculated results added."""
    return {**load, **calculate_load(load)}


def summarize(loads):
    """Dashboard numbers for a list of loads that already have results."""
    count = len(loads)
    if count == 0:
        return None
    profitable = sum(1 for load in loads if load["status"] == "Profitable")
    total_revenue = sum(load["revenue"] for load in loads)
    total_profit = sum(load["net_profit"] for load in loads)
    total_miles = sum(load["total_miles"] for load in loads)
    return {
        "count": count,
        "profitable": profitable,
        "low_margin": sum(1 for load in loads if load["status"] == "Low Margin"),
        "unprofitable": sum(1 for load in loads if load["status"] == "Unprofitable"),
        "profitable_rate": profitable / count * 100,
        "total_revenue": total_revenue,
        "total_profit": total_profit,
        "avg_margin": total_profit / total_revenue * 100,
        "avg_profit_per_mile": total_profit / total_miles,
    }
