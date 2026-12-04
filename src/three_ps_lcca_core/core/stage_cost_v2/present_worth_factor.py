# Years are rounded only to drop float noise (e.g. 7 months / 12), not to shift timing
YEAR_DECIMALS = 9

# A cycle is construction -> use (service life) -> demolition; the next cycle
# starts when demolition ends. The last cycle is cut at the end of the analysis
# period, and the final demolition takes the last demolition_duration years of it.
# Every activity is discounted at the year it starts: a demolition at the end of the
# service life, the rebuild when that demolition ends.
#
# Factors are returned unrounded; only the debug breakdown is rounded for display.


def sum_of_present_worth_factor(
    inflation_rate,
    discount_rate,
    analysis_period,
    interval,
    service_life,
    construction_period=0,
    demolition_duration=0,
    debug=True
):
    i = inflation_rate / 100
    d = discount_rate / 100
    r = (1 + i) / (1 + d)

    years = []
    factors = []

    cycle_length = construction_period + service_life + demolition_duration
    # Use ends where the final demolition starts
    use_end = round(analysis_period - demolition_duration, YEAR_DECIMALS)
    cycle_start = 0

    while cycle_start < analysis_period:
        op_start = cycle_start + construction_period

        # k * interval (not range) so float intervals / service lives work
        k = 1
        # Both sides rounded so float noise can't let an event at the end of service life through
        while round(k * interval, YEAR_DECIMALS) < round(service_life, YEAR_DECIMALS):
            # Round off float noise (e.g. months / 12) before the cut-off check
            year = round(op_start + k * interval, YEAR_DECIMALS)
            k += 1

            if year >= use_end:
                break

            years.append(year)
            factors.append(r ** year)

        cycle_start += cycle_length

    total = sum(factors)

    if debug:
        return {
            "total": total,
            "breakdown": {
                "year_to_pwf": {y: round(p, 3) for y, p in zip(years, factors)},
                "construction_period": construction_period,
                "service_life": service_life,
                "demolition_duration": demolition_duration,
                "interval": interval
            }
        }

    return {"total": total}


def demolition_spwi(
    inflation_rate,
    discount_rate,
    analysis_period,
    service_life,
    construction_period=0,
    demolition_duration_years=0,
    debug=True
):
    i = inflation_rate / 100
    d = discount_rate / 100
    r = (1 + i) / (1 + d)

    cycle_length = construction_period + service_life + demolition_duration_years
    # Final demolition starts here; a rebuild must be finished by the time it starts
    final_demolition_start = round(analysis_period - demolition_duration_years, YEAR_DECIMALS)
    cycle_start = 0

    demolition_years = []  # demolition starts (end of service life)
    rebuild_years = []  # rebuild starts (demolition ends)

    while cycle_start < analysis_period:
        demolition_start = cycle_start + construction_period + service_life
        # Each rounded once from the unrounded sum (rounding twice can slip 1e-9 below the cut-off)
        rebuild_start = round(demolition_start + demolition_duration_years, YEAR_DECIMALS)
        rebuild_done = round(demolition_start + demolition_duration_years + construction_period, YEAR_DECIMALS)

        # Only rebuild if the new bridge is finished by the time the final demolition starts;
        # otherwise the existing bridge stays until the final demolition. With 0-month
        # construction and demolition the demolition can fall on the final one: that is the final one.
        if rebuild_done <= final_demolition_start and round(demolition_start, YEAR_DECIMALS) < final_demolition_start:
            demolition_years.append(round(demolition_start, YEAR_DECIMALS))
            rebuild_years.append(rebuild_start)

        cycle_start += cycle_length

    demolition_pwi = {year: r ** year for year in demolition_years}
    rebuild_pwi = {year: r ** year for year in rebuild_years}
    final_pwi = {final_demolition_start: r ** final_demolition_start}

    result = {
        "demolition": sum(demolition_pwi.values()),
        "reconstruction": sum(rebuild_pwi.values()),
        "final_demolition": final_pwi[final_demolition_start],
    }
    if debug:
        result["demolition_breakdown"] = {y: round(p, 3) for y, p in demolition_pwi.items()}
        result["reconstruction_breakdown"] = {y: round(p, 3) for y, p in rebuild_pwi.items()}
        result["final_demolition_breakdown"] = {y: round(p, 3) for y, p in final_pwi.items()}
    return result
