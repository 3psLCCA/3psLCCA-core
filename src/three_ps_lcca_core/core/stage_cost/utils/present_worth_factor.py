# Years are rounded only to drop float noise (e.g. 7 months / 12), not to shift timing
YEAR_DECIMALS = 9

# A cycle is construction -> use (service life) -> demolition; the next cycle
# starts when demolition ends. The last cycle is cut at the end of the analysis
# period, and the final demolition takes the last demolition_duration years of it.
# Every demolition is discounted at the year it ends.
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
    # Final demolition starts here; a rebuild must be finished before it
    final_demolition_start = round(analysis_period - demolition_duration_years, YEAR_DECIMALS)
    cycle_start = 0

    reconstruction_years = []

    while cycle_start < analysis_period:
        # Demolition ends, and the rebuild starts
        demolition_year = round(
            cycle_start
            + construction_period
            + service_life
            + demolition_duration_years,
            YEAR_DECIMALS,
        )
        # Rounded once from the unrounded sum (rounding twice can slip 1e-9 below the cut-off)
        rebuild_done = round(
            cycle_start
            + construction_period
            + service_life
            + demolition_duration_years
            + construction_period,
            YEAR_DECIMALS,
        )

        # Only rebuild if the new bridge is finished before the final demolition;
        # otherwise the existing bridge stays until the final demolition.
        if rebuild_done < final_demolition_start:
            reconstruction_years.append(demolition_year)

        cycle_start += cycle_length

    final_year = round(analysis_period, YEAR_DECIMALS)

    reconstruction_pwi = {year: r ** year for year in reconstruction_years}
    final_pwi = {final_year: r ** final_year}

    if debug:
        return {
            "reconstruction_demolition": sum(reconstruction_pwi.values()),
            "final_demolition": final_pwi[final_year],
            "reconstruction_demolition_breakdown": {
                y: round(p, 3) for y, p in reconstruction_pwi.items()
            },
            "final_demolition_breakdown": {final_year: round(final_pwi[final_year], 3)}
        }

    return {
        "reconstruction_demolition": sum(reconstruction_pwi.values()),
        "final_demolition": final_pwi[final_year]
    }
