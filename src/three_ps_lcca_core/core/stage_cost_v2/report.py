"""
Tables for stage cost v2 step 1 (timeline and SPWF), laid out as report/template/schedule_report.json.
resolve_schedule() fills a 'tables' dict with {"_notes": ..., "rows": [...]} per table;
report_data() builds the report page (written to report/schedule_report.json in debug mode).
"""

NOTES = {
    "inputs": "Inputs that set when each activity happens and how it is discounted. Present worth factor of a year = r ^ year, with r = (1 + inflation rate) / (1 + discount rate). A cycle is construction, then use for the service life, then demolition; the next cycle starts when demolition ends, and the final demolition ends at the end of the analysis period. Every activity is placed and discounted at the year it starts: a demolition at the end of the service life, the rebuild when that demolition ends, the final demolition one demolition duration before the end of the analysis period.",
    "activities": "How often each activity happens; the years are in the timeline table. Use-stage activities repeat every interval within each service life and stop where the final demolition starts. Reconstruction (demolition, then rebuild) happens at the end of each service life if the rebuild is finished by the time the final demolition starts. Dropped events are blocked by another activity at the same time: demolition and construction block everything, major repair blocks periodic maintenance and other major repairs, major inspection blocks routine inspection. SPWF = sum of r ^ year over the years kept (the PWF column of the timeline). Closure Days = days the bridge is closed to traffic per event (months x 365.2425 / 12, or days as entered); road user cost and vehicular emissions apply only to activities with closure days, as daily road user cost x closure days x SPWF. Inspections and periodic maintenance do not close the bridge.",
    "timeline": "Every year with an activity, the present worth factor of that year (r ^ year), the activities that go ahead, the days each of them takes (in the same order; 0 = done within the day, no closure) and the activities dropped because of a clash.",
}

YEAR_DP = 4
FACTOR_DP = 6
DAYS_DP = 4


def table(name, rows):
    return {"_notes": NOTES[name], "rows": rows}


def inputs_rows(general, demolition_months, r):
    return [
        {"Param": "Analysis Period", "Key": "analysis_period_years",
         "Value": general["analysis_period_years"], "Unit": "years"},
        {"Param": "Service Life", "Key": "service_life_years",
         "Value": general["service_life_years"], "Unit": "years"},
        {"Param": "Construction Period", "Key": "construction_period_months",
         "Value": general["construction_period_months"], "Unit": "months"},
        {"Param": "Demolition Duration", "Key": "demolition_duration_in_months",
         "Value": demolition_months, "Unit": "months"},
        {"Param": "Inflation Rate", "Key": "inflation_rate_percent",
         "Value": general["inflation_rate_percent"], "Unit": "%"},
        {"Param": "Discount Rate", "Key": "discount_rate_percent",
         "Value": general["discount_rate_percent"], "Unit": "%"},
        {"Param": "Present Worth Ratio (r)", "Key": "r",
         "Value": round(r, FACTOR_DP), "Unit": "-"},
    ]


def _days(d):
    """Days rounded for display; None (no duration) stays None."""
    return None if d is None else round(d, DAYS_DP)


def activity_row(activity, interval, closure_days, events, dropped, spwf):
    return {
        "Activity": activity, "Interval_Years": interval, "Closure_Days": _days(closure_days),
        "Events": events, "Dropped_Events": dropped, "SPWF": round(spwf, FACTOR_DP),
    }


def timeline_row(year, pwf, activities, duration_days, dropped):
    return {"Year": round(year, YEAR_DP), "PWF": round(pwf, FACTOR_DP), "Activities": activities,
            "Duration_Days": [_days(d) for d in duration_days], "Dropped": dropped}


def report_data(tables):
    """The report page for the timeline and SPWF tables."""
    return {"report_title": "Stage Cost Timeline and SPWF Report", "tables": tables}
