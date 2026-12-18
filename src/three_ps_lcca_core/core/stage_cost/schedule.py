"""
Schedule: the years each activity happens and the SPWF of each activity. No costs are
calculated here.

    1. Planned years: from the analysis period, service life, construction period,
       demolition duration and the use-stage intervals (present_worth_factor.py).
    2. Clashes (only with detect_clashes=True): activities that cannot happen together
       are dropped (clash_detector.py).
    3. SPWF: for each activity, the sum of r ** year over the years that remain.
    4. Closure days: days each event closes the bridge to traffic. Only construction,
       demolition, major repair and bearing and joint replacement close it, so only
       these carry road user cost. Inspections and maintenance have none.

The end-of-life routes (reuse, scrap, dumping) happen at every demolition: the ones
before a rebuild and the final one. They use the demolition years.
"""

from ...constants import DAYS_IN_YEAR
from ..utils.clash_detector import dropped_events, durations_from_inputs
from .present_worth_factor import ratio, pwf, spwf, use_stage_years, end_of_life_years

# Activity -> its class in the clash detector (clash_detector.ACTIVITIES)
CLASS_OF = {
    "initial_construction": "construction",
    "demolition": "demolition",
    "reconstruction": "construction",  # the rebuild, starts when the demolition ends
    "final_demolition": "demolition",
    "routine_inspection": "routine_inspection",
    "periodic_maintenance": "periodic_maintenance",
    "major_inspection": "major_inspection",
    "major_repair": "major_repair",
    "bearing_replacement": "bearing_replacement",
    "expansion_joint_replacement": "expansion_joint_replacement",
}


def use_stage_intervals(inputs):
    """Use-stage activity -> interval in years."""
    use = inputs["use_stage"]
    return {
        "routine_inspection": use["routine"]["inspection"]["interval_in_years"],
        "periodic_maintenance": use["routine"]["maintenance"]["interval_in_years"],
        "major_inspection": use["major"]["inspection"]["interval_in_years"],
        "major_repair": use["major"]["repair"]["interval_in_years"],
        "bearing_replacement": use["replacement_of_bearings"]["interval_in_years"],
        "expansion_joint_replacement": use["replacement_of_expansion_joints"]["interval_in_years"],
    }


def closure_days(inputs):
    """Activity -> days one event closes the bridge to traffic; None if it does not close it."""
    durations = durations_from_inputs(inputs)
    days = {}
    for activity, clash_class in CLASS_OF.items():
        days[activity] = durations[clash_class] * DAYS_IN_YEAR if clash_class in durations else None
    return days


def planned_years(inputs):
    """Activity -> list of years it happens, before clashes are removed."""
    durations = durations_from_inputs(inputs)
    general = inputs["general_parameters"]
    analysis_period = general["analysis_period_years"]
    service_life = general["service_life_years"]
    construction_years = durations["construction"]
    demolition_years = durations["demolition"]

    years = {"initial_construction": [0]}
    years.update(end_of_life_years(analysis_period, service_life, construction_years, demolition_years))
    for activity, interval in use_stage_intervals(inputs).items():
        years[activity] = use_stage_years(analysis_period, service_life, interval,
                                          construction_years, demolition_years)
    return years


def schedule(inputs, detect_clashes=False):
    """
    The schedule and the SPWF of each activity.
    inputs: the clean copy from validate_input.
    detect_clashes: off by default, so every planned event is kept. True drops the
    events that clash with another activity (clash_detector.py).

        {"activities": {activity: {"years": [...], "dropped_years": [...],
                                   "spwf": ..., "closure_days": ...}},
         "timeline":   {year: {"pwf": r ** year, "activities": [...], "dropped": [...]}}}

    closure_days is None for activities that do not close the bridge.
    Factors are not rounded.
    """
    general = inputs["general_parameters"]
    r = ratio(general["inflation_rate_percent"], general["discount_rate_percent"])
    years = planned_years(inputs)
    days = closure_days(inputs)

    # Every event as (year, activity); the clash detector says which to drop
    events = [(year, activity) for activity, activity_years in years.items() for year in activity_years]
    dropped = set()
    if detect_clashes:
        # The clash detector works on clash classes, so give it each event's class
        clash_events = [(year, CLASS_OF[activity]) for year, activity in events]
        dropped_indexes = dropped_events(clash_events, durations_from_inputs(inputs))
        dropped = {events[n] for n in dropped_indexes}

    activities = {}
    timeline = {}
    for activity, activity_years in years.items():
        # Split the planned years into the ones kept and the ones the clash detector dropped
        kept = [year for year in activity_years if (year, activity) not in dropped]
        dropped_years = [year for year in activity_years if (year, activity) in dropped]
        activities[activity] = {
            "years": kept,
            "dropped_years": dropped_years,
            "spwf": spwf(r, kept),
            "closure_days": days[activity],
        }
        for year in activity_years:
            entry = timeline.setdefault(year, {"pwf": pwf(r, year), "activities": [], "dropped": []})
            list_name = "dropped" if (year, activity) in dropped else "activities"
            entry[list_name].append(activity)

    return {"activities": activities, "timeline": dict(sorted(timeline.items()))}
