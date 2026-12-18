"""
Cash flow of the stage costs, by year from the base (year 0).

The years come from the schedule (stage_cost/schedule.py): only the years each activity
is kept are listed. Each cost is stored once, under its activity, with the output key
names of the stage costs (stage_cost/costs.py LAYOUT), at the value of one event
(costs_per_event). Each year lists its activities:

    {"all_components": {activity: {output key: cost per event at base-year prices}},
     "years": {year: {"pwf": r ** year, "inflation_factor": (1 + i) ** year,
                      "activities": [activity, ...]}}}

Each stage total is cost x SPWF of its activity. The cost actually paid that year (inflated) is cost x inflation_factor, and its present
value is cost x pwf. At year 0 both factors are 1.
pwf and inflation_factor are shown to 5 decimals, so the sum of cost x pwf matches the
stage totals to about that precision.
"""

from ..stage_cost.present_worth_factor import ratio, pwf

FACTOR_DECIMALS = 5


def build_cash_flow(general, activities, per_event):
    """
    Called only by calculate_stage_costs(..., cash_flow=True), which has already worked
    these out, so the schedule and the values are not worked out twice.

    general:    inputs["general_parameters"].
    activities: schedule(...)["activities"].
    per_event:  activity -> output key -> value of one event (costs_by_output_key).
    """
    inflation = 1 + general["inflation_rate_percent"] / 100
    r = ratio(general["inflation_rate_percent"], general["discount_rate_percent"])

    # An activity with no kept years (e.g. no rebuild) has no cash flow
    all_components = {activity: keys for activity, keys in per_event.items()
                      if activities[activity]["years"]}

    # Each year an activity is kept, with its factors
    years = {}
    for activity in all_components:
        for year in activities[activity]["years"]:
            entry = years.setdefault(year, {
                "pwf": round(pwf(r, year), FACTOR_DECIMALS),
                "inflation_factor": round(inflation ** year, FACTOR_DECIMALS),
                "activities": [],
            })
            entry["activities"].append(activity)

    return {"all_components": all_components, "years": dict(sorted(years.items()))}
