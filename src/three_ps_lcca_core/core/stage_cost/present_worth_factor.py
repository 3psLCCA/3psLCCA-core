"""
Present worth factor (PWF), and the years each activity happens.

    r = (1 + inflation) / (1 + discount)
    a cost at year t is worth  cost x r ** t  today (its PWF is r ** t)

Life cycle: construction -> use (service life) -> end of life (demolition). The next
cycle starts when the demolition ends. The last cycle is cut at the end of the analysis
period, and the final demolition takes the last demolition_years of it.

Every activity is discounted at the year it starts: a demolition at the end of the
service life, the rebuild when that demolition ends.
"""

# Years are rounded only to drop float noise (e.g. 7 months / 12), not to shift timing
YEAR_DECIMALS = 9


def ratio(inflation_rate_percent, discount_rate_percent):
    """r = (1 + inflation) / (1 + discount)."""
    return (1 + inflation_rate_percent / 100) / (1 + discount_rate_percent / 100)


def pwf(r, year):
    """Present worth factor of one event at this year."""
    return r ** year


def spwf(r, years):
    """Sum of present worth factors over these years."""
    return sum(pwf(r, year) for year in years)


def clean_year(year):
    """The year without float noise."""
    return round(year, YEAR_DECIMALS)


def require_above_zero(name, value):
    """Stop with an error when a step length is not above 0: the year loops would never end.
    The input validator already checks this; the guard is for direct calls."""
    if not value > 0:
        raise ValueError(f"{name} must be above 0, got {value!r}")


def use_stage_years(analysis_period, service_life, interval, construction_years=0, demolition_years=0):
    """
    Years a use-stage activity happens: every 'interval' years of the service life, in
    every cycle. Not at the end of the service life (the demolition is there), and not
    once the final demolition has started.
    """
    years = []
    cycle_length = construction_years + service_life + demolition_years
    require_above_zero("interval", interval)
    require_above_zero("cycle length", cycle_length)
    use_end = clean_year(analysis_period - demolition_years)  # the final demolition starts here
    cycle_start = 0

    while cycle_start < analysis_period:
        use_start = cycle_start + construction_years

        # k * interval (not range) so intervals and service lives can be decimals
        k = 1
        while clean_year(k * interval) < clean_year(service_life):
            year = clean_year(use_start + k * interval)
            if year >= use_end:
                break
            years.append(year)
            k += 1

        cycle_start += cycle_length

    return years


def end_of_life_years(analysis_period, service_life, construction_years=0, demolition_years=0):
    """
    Years of the end-of-life activities:

        "demolition":       demolitions before a rebuild (at the end of each service life)
        "reconstruction":   rebuilds (when that demolition ends)
        "final_demolition": the last demolition, demolition_years before the analysis period ends

    A demolition and rebuild only happen if the new bridge is finished by the time the
    final demolition starts; otherwise the existing bridge stays until the final one.
    """
    final_start = clean_year(analysis_period - demolition_years)
    cycle_length = construction_years + service_life + demolition_years
    require_above_zero("cycle length", cycle_length)
    cycle_start = 0

    demolitions = []
    rebuilds = []

    while cycle_start < analysis_period:
        demolition_start = cycle_start + construction_years + service_life
        # Each rounded once from the unrounded sum (rounding twice can slip 1e-9 below the cut-off)
        rebuild_start = clean_year(demolition_start + demolition_years)
        rebuild_done = clean_year(demolition_start + demolition_years + construction_years)

        # With 0-month construction and demolition, a demolition can fall on the final one:
        # it is then the final one
        rebuild_finished_in_time = rebuild_done <= final_start
        starts_before_final_demolition = clean_year(demolition_start) < final_start
        if rebuild_finished_in_time and starts_before_final_demolition:
            demolitions.append(clean_year(demolition_start))
            rebuilds.append(rebuild_start)

        cycle_start += cycle_length

    return {
        "demolition": demolitions,
        "reconstruction": rebuilds,
        "final_demolition": [final_start],
    }
