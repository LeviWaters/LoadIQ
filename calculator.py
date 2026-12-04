"""
APPLICATION TIER - calculator.py

The business logic of LoadIQ. These functions take the numbers a dispatcher
enters and decide whether the load is worth hauling.

All results are ESTIMATES based on what the dispatcher enters before the
trip, not actual (realized) profit after the trip.
"""
import math

# Profit margin (%) a load must reach to be called "Profitable".
#   margin >= 10%           -> Profitable   (Accept)
#   0% <= margin < 10%      -> Low Margin   (Negotiate rate)
#   net profit below $0     -> Unprofitable (Decline)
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
        target rate     = total expenses / (1 - 10%)   (see target_rate below)
    """
    revenue = load["revenue"]
    total_miles = load["loaded_miles"] + load["empty_miles"]

    fuel_gallons = total_miles / load["mpg"]
    fuel_cost = fuel_gallons * load["fuel_price"]
    driver_cost = total_miles * load["driver_pay_rate"]
    overhead_cost = total_miles * load["overhead_per_mile"]
    tolls = load["tolls"]
    other = load["other_expenses"]

    total_expenses = round(fuel_cost + driver_cost + overhead_cost + tolls + other, 2)

    # Round to what the screen shows (cents and one decimal place) BEFORE
    # deciding, so the status badge always agrees with the numbers displayed.
    net_profit = round(revenue - total_expenses, 2)
    profit_margin = round(net_profit / revenue * 100, 1)
    status, recommendation = get_decision(net_profit, profit_margin)

    target = target_rate(total_expenses)

    return {
        "total_miles": total_miles,
        "fuel_gallons": round(fuel_gallons, 1),
        "fuel_cost": round(fuel_cost, 2),
        "driver_cost": round(driver_cost, 2),
        "overhead_cost": round(overhead_cost, 2),
        "total_expenses": total_expenses,
        "net_profit": net_profit,
        "profit_margin": profit_margin,
        "revenue_per_mile": round(revenue / total_miles, 2),
        "cost_per_mile": round(total_expenses / total_miles, 2),
        "profit_per_mile": round(net_profit / total_miles, 2),
        "status": status,
        "recommendation": recommendation,
        # Rate tools for the dispatcher
        "break_even_rate": total_expenses,
        "target_rate": target,
        "target_rate_per_loaded_mile": round(target / load["loaded_miles"], 2),
        "rate_gap": round(target - revenue, 2),  # > 0 means ask for this much more
    }


def get_decision(net_profit, profit_margin):
    """Turn net profit and profit margin into a status label and a recommendation."""
    if net_profit < 0:
        return "Unprofitable", "Decline"
    if profit_margin >= TARGET_MARGIN:
        return "Profitable", "Accept"
    return "Low Margin", "Negotiate rate"  # 0% up to (but not including) 10%


def target_rate(total_expenses, margin=TARGET_MARGIN):
    """
    Minimum revenue that keeps `margin` percent of the rate as profit.

    If profit must be 10% of revenue, expenses can only be 90% of revenue:
        revenue x (1 - 0.10) = expenses   ->   revenue = expenses / 0.90
    Example: $900 of expenses / 0.90 = $1,000 rate ($100 profit = 10%).

    We round UP to the next cent. Rounding to the nearest cent could land just
    below the target (e.g. $1.111 -> $1.11 is only a 9.9% margin).
    The inner round(..., 6) removes tiny computer math errors first, so
    $900 / 0.90 stays $1,000.00 instead of becoming $1,000.01.
    """
    cents = total_expenses / (1 - margin / 100) * 100
    return math.ceil(round(cents, 6)) / 100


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


# ---------- Dashboard helpers ----------
STATUSES = ["Profitable", "Low Margin", "Unprofitable"]


def summarize(loads):
    """Dashboard numbers for a list of loads that already have results."""
    count = len(loads)
    if count == 0:
        return None
    total_revenue = sum(load["revenue"] for load in loads)
    total_profit = sum(load["net_profit"] for load in loads)
    total_miles = sum(load["total_miles"] for load in loads)

    # How many loads fall in each status, for the distribution chart.
    distribution = []
    for status in STATUSES:
        status_count = sum(1 for load in loads if load["status"] == status)
        distribution.append({
            "status": status,
            "count": status_count,
            "percent": status_count / count * 100,
        })

    return {
        "count": count,
        "distribution": distribution,
        "total_revenue": total_revenue,
        "total_profit": total_profit,
        # "Overall" = totals divided by totals (bigger loads count more).
        "overall_margin": total_profit / total_revenue * 100,
        "overall_profit_per_mile": total_profit / total_miles,
    }


def profit_chart(loads):
    """
    Bar sizes for the "Estimated net profit by load" chart.

    The biggest profit or loss gets the longest bar. If any load loses money,
    the zero line sits in the middle so losses can extend to the left.
    """
    if not loads:
        return None
    largest = max(abs(load["net_profit"]) for load in loads) or 1
    has_loss = any(load["net_profit"] < 0 for load in loads)
    half = 50 if has_loss else 100  # how much of the track one side may use

    rows = []
    for load in loads:
        rows.append({
            "id": load["id"],
            "load_number": load["load_number"],
            "net_profit": load["net_profit"],
            "status": load["status"],
            "width": abs(load["net_profit"]) / largest * half,
        })
    return {"rows": rows, "zero_at": 50 if has_loss else 0}
