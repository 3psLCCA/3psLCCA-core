"""
Clash detector for the cash-flow timeline.

Works on a timeline of components by year (mark_clashes):

    year -> {"pwf": ..., "inflation_factor": ..., "components": {item: cost}}

Three rules decide what cannot happen at the same time (the BLOCKS matrix):

    1. Demolition and construction block every other activity, and each other
       (construction cannot start before demolition is over). Construction also
       blocks construction: a new one cannot start before the last one is over.
    2. Major repair blocks periodic maintenance (routine maintenance), and a major
       repair cannot start while another is still running.
    3. Major inspection blocks routine inspection.

Everything else can happen together. A blocked activity is dropped; the blocking
one goes ahead.

"At the same time" means the time spans overlap, using half-open spans
[year, year + duration), the usual convention for clash checks: an activity holds its
start but not its end, so one ending as another starts is a sequence (e.g. the rebuild
starting when demolition ends). Activities with no duration by nature (inspections,
routine maintenance) are points: a point at t clashes with [s, e) when s <= t < e, and
with another point at the same t. An activity entered with 0 duration takes no time.
"""

from bisect import bisect_right

from ...constants import DAYS_IN_YEAR

# Span edges are compared at 6 decimals (~30 s): years arrive rounded to 9, and adding a
# duration to a rounded year can land 1e-9 past the next activity's start
SPAN_DECIMALS = 6

# Timeline component -> activity
ACTIVITY_OF = {
    # Demolition (reconstruction and end of life)
    "total_demolition_and_disposal_costs": "demolition",
    "total_scrap_value": "demolition",
    "carbon_costs_demolition_and_disposal": "demolition",
    "demolition_vehicular_emission_cost": "demolition",
    "ruc_demolition": "demolition",
    # Construction (initial and reconstruction)
    "initial_construction_cost": "construction",
    "initial_material_carbon_emission_cost": "construction",
    "initial_vehicular_emission_cost": "construction",
    "initial_road_user_cost": "construction",
    "time_cost_of_loan": "construction",
    "cost_of_reconstruction_after_demolition": "construction",
    "carbon_cost_of_reconstruction_after_demolition": "construction",
    "reconstruction_vehicular_emission_cost": "construction",
    "ruc_reconstruction": "construction",
    # Major repair
    "major_repair_cost": "major_repair",
    "major_repair_material_carbon_emission_costs": "major_repair",
    "major_repair_vehicular_emission_costs": "major_repair",
    "major_repair_road_user_costs": "major_repair",
    # Bearing replacement
    "replacement_costs_for_bearings": "bearing_replacement",
    "vehicular_emission_costs_for_replacement_of_bearings": "bearing_replacement",
    "road_user_costs_for_replacement_of_bearings": "bearing_replacement",
    # Expansion joint replacement
    "replacement_costs_for_expansion_joints": "expansion_joint_replacement",
    "vehicular_emission_costs_for_replacement_of_expansion_joints": "expansion_joint_replacement",
    "road_user_costs_for_replacement_of_expansion_joints": "expansion_joint_replacement",
    # Periodic maintenance (routine maintenance)
    "periodic_maintenance": "periodic_maintenance",
    "periodic_carbon_costs": "periodic_maintenance",
    # Inspections
    "major_inspection_costs": "major_inspection",
    "routine_inspection_costs": "routine_inspection",
}

ACTIVITIES = [
    "demolition",                     # DEM
    "construction",                   # CON
    "major_repair",                   # MR
    "major_inspection",               # MI
    "bearing_replacement",            # BR
    "expansion_joint_replacement",    # EJ
    "periodic_maintenance",           # PM
    "routine_inspection",             # RI
]

# BLOCKS[row][col] = 1: the row activity blocks the column activity (column one dropped).
# Rows are checked top to bottom, so a blocker that is itself blocked (e.g. a major
# repair during construction) is dropped first and then blocks nothing.
BLOCKS = [
    # DEM CON  MR  MI  BR  EJ  PM  RI
    [  0,  1,  1,  1,  1,  1,  1,  1],  # DEM
    [  1,  1,  1,  1,  1,  1,  1,  1],  # CON
    [  0,  0,  1,  0,  0,  0,  1,  0],  # MR
    [  0,  0,  0,  0,  0,  0,  0,  1],  # MI
    [  0,  0,  0,  0,  0,  0,  0,  0],  # BR
    [  0,  0,  0,  0,  0,  0,  0,  0],  # EJ
    [  0,  0,  0,  0,  0,  0,  0,  0],  # PM
    [  0,  0,  0,  0,  0,  0,  0,  0],  # RI
]

def durations_from_inputs(stage_params):
    """Activity -> duration in years, from the stage parameters. Inspections and maintenance have none."""
    general = stage_params["general"]
    use = stage_params["stage_costs"]
    return {
        "construction": general["construction_period_months"] / 12,
        "demolition": stage_params["end_of_life_stage_costs"]["demolition_and_disposal"][
            "duration_in_months"
        ] / 12,
        "major_repair": use["major"]["repair"].get("duration_in_months", 0) / 12,
        "bearing_replacement": use["replacement_of_bearings"].get("duration_in_days", 0) / DAYS_IN_YEAR,
        "expansion_joint_replacement": use["replacement_of_expansion_joints"].get(
            "duration_in_days", 0
        ) / DAYS_IN_YEAR,
    }


def _overlaps(a, b):
    """Spans (start, end, is_point) share time: half-open [start, end), a point is a single time."""
    (s1, e1, p1), (s2, e2, p2) = a, b
    if p1 and p2:
        return s1 == s2
    if p1:
        return s2 <= s1 < e2
    if p2:
        return s1 <= s2 < e1
    return s1 < e2 and s2 < e1


def _blocked(span, kept_lists):
    """True if span overlaps any kept span. Only spans starting by span's end and reaching span's start are checked."""
    for starts, spans, max_end in kept_lists:
        k = bisect_right(starts, span[1]) - 1
        while k >= 0 and max_end[k] >= span[0]:
            if _overlaps(spans[k], span):
                return True
            k -= 1
    return False


def dropped_events(events, durations=None):
    """
    Indexes of the events that are dropped. events: list of (year, activity), activity
    from ACTIVITIES. durations: activity -> years (missing = a point in time).
    """
    durations = durations or {}

    # Each event with its time span (start, end, is_point)
    spans = []
    for n, (year, activity) in enumerate(events):
        y = float(year)
        d = durations.get(activity, 0)
        span = (round(y, SPAN_DECIMALS), round(y + d, SPAN_DECIMALS), activity not in durations)
        spans.append((y, activity, span, n))

    # In BLOCKS row order; an event is dropped if a kept event that blocks it overlaps it
    i = ACTIVITIES.index
    spans.sort(key=lambda e: (i(e[1]), e[0]))
    blockers = {b: [a for a in ACTIVITIES if BLOCKS[i(a)][i(b)]] for b in ACTIVITIES}
    # Kept spans per activity, in start order (events of one activity come in year order),
    # with the running max end so the backward search stops once nothing earlier reaches back
    kept = {a: ([], [], []) for a in ACTIVITIES}  # starts, spans, max end so far
    dropped = set()
    for year, activity, span, n in spans:
        if _blocked(span, (kept[a] for a in blockers[activity])):
            dropped.add(n)
        elif span[2] or span[0] < span[1]:  # an activity with 0 duration takes no time: blocks nothing
            starts, kept_spans, max_end = kept[activity]
            starts.append(span[0])
            kept_spans.append(span)
            max_end.append(max(span[1], max_end[-1]) if max_end else span[1])
    return dropped


def mark_clashes(timeline, durations=None):
    """
    Copy of the timeline with every year marked: all original "components" are
    kept, plus
        "clash_detected": True if any of that year's components is dropped,
        "clashing_components": the components dropped (blocked by another activity),
        "recommended_components": the components that go ahead.
    The input is not changed. durations: activity -> years (missing = a point in time).
    """
    # One event per (year, activity)
    events = sorted({(float(year), ACTIVITY_OF[item])
                     for year, entry in timeline.items()
                     for item in entry.get("components", {}) if item in ACTIVITY_OF})
    dropped = {events[n] for n in dropped_events(events, durations)}

    marked = {}
    for year, entry in timeline.items():
        components = entry.get("components", {})
        out = [item for item in components if (float(year), ACTIVITY_OF.get(item)) in dropped]
        marked[year] = {
            **entry,
            "clash_detected": bool(out),
            "clashing_components": out,
            "recommended_components": [item for item in components if item not in out],
        }
    return marked
