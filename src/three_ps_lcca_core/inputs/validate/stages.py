"""The three stages: initial stage, use stage and end of life.

Sign rule: positive = a cost or an emission; negative = a credit, a revenue or a
removal of CO2. The engine keeps every sign; the caller decides how to add them up.
"""
from three_ps_lcca_core.inputs.input_validation import number


# ---------------------------------------------------------------- Initial stage

INITIAL_STAGE = {
    # Also used for each reconstruction
    "construction": {
        "cost": number(min=0),
        # May be negative, for example carbon stored in timber
        "emissions_in_kgCO2e": number(),
    },
}


# ---------------------------------------------------------------- Use stage
# Emissions of the use stage may be negative too (see VALIDATIONS.md, section 7)

INSPECTION = {
    "cost_per_inspection": number(min=0),
    "interval_in_years": number(above=0),
}

USE_STAGE = {
    "routine": {
        "inspection": INSPECTION,
        "maintenance": {
            "cost_per_maintenance": number(min=0),
            "kgCO2e_per_maintenance": number(),
            "interval_in_years": number(above=0),
        },
    },
    "major": {
        "inspection": INSPECTION,
        "repair": {
            "cost_per_repair": number(min=0),
            "kgCO2e_per_repair": number(),
            "interval_in_years": number(above=0),
            "duration_in_months": number(above=0),
        },
    },
    "replacement_of_bearings": {
        "cost_per_replacement": number(min=0),
        "interval_in_years": number(above=0),
        "duration_in_days": number(above=0),
    },
    "replacement_of_expansion_joints": {
        "cost_per_replacement": number(min=0),
        "interval_in_years": number(above=0),
        "duration_in_days": number(above=0),
    },
}


# ---------------------------------------------------------------- End of life

# One end-of-life route: reuse, scrap or dumping. Both values may be negative or
# positive: for example reuse is often a credit, but in some projects it costs more
# than it saves. The engine keeps the sign. Each value is the net of the work (usually
# positive) and the credit for new material that is not made (module D, usually negative).
ROUTE = {
    "cost": number(),
    "emissions_in_kgCO2e": number(),
}

END_OF_LIFE = {
    # Taking the bridge down, without reuse, scrap or dumping.
    # Applies at every demolition: before each reconstruction and at the final one
    "demolition": {
        "cost": number(min=0),
        "emissions_in_kgCO2e": number(),
        "duration_in_months": number(min=0),
    },
    "reuse": ROUTE,
    "scrap": ROUTE,
    "dumping": ROUTE,
}


# ---------------------------------------------------------------- Occurrences

# Each activity is worked out once per occurrence, so a tiny interval (say 1e-12 years)
# would run for hours. More occurrences than this in the analysis period is an error.
MAX_OCCURRENCES = 10_000


def use_stage_intervals(use_stage):
    """Input path -> interval_in_years, for each use-stage activity."""
    return {
        "use_stage.routine.inspection.interval_in_years": use_stage["routine"]["inspection"]["interval_in_years"],
        "use_stage.routine.maintenance.interval_in_years": use_stage["routine"]["maintenance"]["interval_in_years"],
        "use_stage.major.inspection.interval_in_years": use_stage["major"]["inspection"]["interval_in_years"],
        "use_stage.major.repair.interval_in_years": use_stage["major"]["repair"]["interval_in_years"],
        "use_stage.replacement_of_bearings.interval_in_years":
            use_stage["replacement_of_bearings"]["interval_in_years"],
        "use_stage.replacement_of_expansion_joints.interval_in_years":
            use_stage["replacement_of_expansion_joints"]["interval_in_years"],
    }


def check_occurrences(general, use_stage):
    """Errors for the service life and use-stage intervals that repeat too often."""
    analysis_period = general["analysis_period_years"]
    intervals = {"general_parameters.service_life_years": general["service_life_years"],
                 **use_stage_intervals(use_stage)}
    return [f"{path}: analysis period ({analysis_period} years) / {years} years gives more than "
            f"{MAX_OCCURRENCES} occurrences. Use a longer interval or a shorter analysis period."
            for path, years in intervals.items() if analysis_period / years > MAX_OCCURRENCES]


def use_stage_warnings(general, use_stage):
    """Values that do not stop the run but may not do what the user expects."""
    messages = []
    # A repair cannot start while the previous one is still running: the overlapping one is dropped
    repair = use_stage["major"]["repair"]
    if repair["duration_in_months"] > repair["interval_in_years"] * 12:
        messages.append(f"use_stage.major.repair: duration ({repair['duration_in_months']} months) is longer "
                        f"than the interval ({repair['interval_in_years']} years), so repairs that start "
                        f"while the previous one is running are dropped.")
    # An interval that is not shorter than the service life never happens
    service_life = general["service_life_years"]
    for path, years in use_stage_intervals(use_stage).items():
        if years >= service_life:
            messages.append(f"{path} ({years} years) is not shorter than service life ({service_life} years), "
                            f"so it never happens and its cost is 0.")
    return messages


def check_build_and_demolish(general, end_of_life):
    """Error when the bridge cannot be built and taken down within the analysis period."""
    construction_months = general["construction_period_months"]
    demolition_months = end_of_life["demolition"]["duration_in_months"]
    analysis_period = general["analysis_period_years"]
    if construction_months + demolition_months > analysis_period * 12:
        return [f"general_parameters.construction_period_months ({construction_months} months) + "
                f"end_of_life.demolition.duration_in_months ({demolition_months} months) "
                f"is longer than the analysis period ({analysis_period} years)."]
    return []
