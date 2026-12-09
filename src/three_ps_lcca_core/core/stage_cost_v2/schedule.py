"""
Stage cost v2, step 1: the conflict-free timeline and the SPWF of each activity.
No costs are calculated here.

    1. Schedule: every year each activity occurs, from the analysis period, service
       life, construction period, demolition duration and the activity intervals
       (same rules as present_worth_factor.py).
    2. Clashes: activities that cannot happen together are dropped (clash_detector.py).
    3. SPWF: for each activity, the sum of r ** year over the years that remain,
       r = (1 + inflation) / (1 + discount).
    4. Closure days: days each event closes the bridge to traffic. Only these events
       (construction, demolition, major repair, bearing and joint replacement) carry
       road user cost; inspections and maintenance have none.

Later steps price each activity as cost per event x its spwf.
"""

from ...constants import DAYS_IN_YEAR
from .present_worth_factor import sum_of_present_worth_factor, demolition_spwi
from ..utils.clash_detector import dropped_events, durations_from_inputs
from .report import table, inputs_rows, activity_row, timeline_row

# Activity -> clash class (clash_detector.ACTIVITIES)
CLASS_OF = {
    "initial_construction": "construction",
    "demolition": "demolition",
    "reconstruction": "construction",  # rebuild, starts when the demolition ends
    "final_demolition": "demolition",
    "routine_inspection": "routine_inspection",
    "periodic_maintenance": "periodic_maintenance",
    "major_inspection": "major_inspection",
    "major_repair": "major_repair",
    "bearing_replacement": "bearing_replacement",
    "expansion_joint_replacement": "expansion_joint_replacement",
}


def _r(general):
    return (1 + general["inflation_rate_percent"] / 100) / (1 + general["discount_rate_percent"] / 100)


def demolition_months(stage_params):
    return stage_params["end_of_life_stage_costs"]["demolition_and_disposal"]["duration_in_months"]


def activity_intervals(stage_params):
    """Use-stage activity -> interval in years."""
    use = stage_params["stage_costs"]
    return {
        "routine_inspection": use["routine"]["inspection"]["interval_in_years"],
        "periodic_maintenance": use["routine"]["maintenance"]["interval_in_years"],
        "major_inspection": use["major"]["inspection"]["interval_in_years"],
        "major_repair": use["major"]["repair"]["interval_in_years"],
        "bearing_replacement": use["replacement_of_bearings"]["interval_in_years"],
        "expansion_joint_replacement": use["replacement_of_expansion_joints"]["interval_in_years"],
    }


def schedule(stage_params):
    """Activity -> list of years it occurs, before clashes are removed."""
    general = stage_params["general"]
    common = dict(
        inflation_rate=general["inflation_rate_percent"],
        discount_rate=general["discount_rate_percent"],
        analysis_period=general["analysis_period_years"],
        service_life=general["service_life_years"],
        construction_period=general["construction_period_months"] / 12,
    )
    demolition = demolition_months(stage_params) / 12
    dem = demolition_spwi(**common, demolition_duration_years=demolition, debug=True)

    years = {
        "initial_construction": [0],
        "demolition": list(dem["demolition_breakdown"]),
        "reconstruction": list(dem["reconstruction_breakdown"]),
        "final_demolition": list(dem["final_demolition_breakdown"]),
    }
    for activity, interval in activity_intervals(stage_params).items():
        pwf = sum_of_present_worth_factor(**common, interval=interval,
                                          demolition_duration=demolition, debug=True)
        years[activity] = list(pwf["breakdown"]["year_to_pwf"])
    return years


def resolve_schedule(stage_params, tables=None):
    """
    The schedule with clashes removed, and the SPWF of each activity:

        {"activities": {activity: {"years": [...], "dropped_years": [...], "spwf": ...,
                                   "closure_days": ...}},
         "timeline": {year: {"pwf": r ** year, "activities": [...], "dropped": [...]}}}

    Factors are unrounded. If 'tables' is a dict, the report tables are added to it.
    """
    general = stage_params["general"]
    r = _r(general)
    years = schedule(stage_params)
    durations = durations_from_inputs(stage_params)

    events = [(y, a) for a, ys in years.items() for y in ys]
    dropped = {events[n] for n in dropped_events([(y, CLASS_OF[a]) for y, a in events], durations)}

    activities = {}
    timeline = {}
    for a, ys in years.items():
        kept = [y for y in ys if (y, a) not in dropped]
        activities[a] = {
            "years": kept,
            "dropped_years": [y for y in ys if (y, a) in dropped],
            "spwf": sum(r ** y for y in kept),
            # None: no duration (inspections, routine maintenance); no closure is priced
            "closure_days": durations[CLASS_OF[a]] * DAYS_IN_YEAR if CLASS_OF[a] in durations else None,
        }
        for y in ys:
            entry = timeline.setdefault(y, {"pwf": r ** y, "activities": [], "dropped": []})
            entry["dropped" if (y, a) in dropped else "activities"].append(a)

    timeline = dict(sorted(timeline.items()))

    if tables is not None:
        intervals = activity_intervals(stage_params)
        tables["inputs"] = table("inputs", inputs_rows(general, demolition_months(stage_params), r))
        tables["activities"] = table("activities", [
            activity_row(a, intervals.get(a), v["closure_days"], len(v["years"]), len(v["dropped_years"]),
                         v["spwf"])
            for a, v in activities.items()])
        tables["timeline"] = table("timeline", [
            timeline_row(y, e["pwf"], e["activities"], [activities[a]["closure_days"] for a in e["activities"]],
                         e["dropped"]) for y, e in timeline.items()])

    return {"activities": activities, "timeline": timeline}
