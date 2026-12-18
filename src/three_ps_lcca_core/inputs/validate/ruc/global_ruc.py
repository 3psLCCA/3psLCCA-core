"""Global road user cost: the daily road user cost and its vehicular emissions are given
directly, for any country. Used when use_global_road_user_calculations = True."""
from three_ps_lcca_core.inputs.input_validation import number, validate_at

# Global mode: the daily road user cost and its vehicular emissions are given directly.
DAILY_RUC = "daily_road_user_cost_with_vehicular_emissions"

DAILY_ROAD_USER_COST = {
    "total_daily_ruc": number(min=0),
    "total_carbon_emission": {
        "total_emission_kgCO2e": number(min=0),
    },
}


def validate_global_ruc_input(data, errors):
    """The daily road user cost block of the global input."""
    if DAILY_RUC not in data:
        errors.append(f"{DAILY_RUC}: missing (needed when use_global_road_user_calculations = True)")
        return None
    return validate_at(data, DAILY_RUC, DAILY_ROAD_USER_COST, errors)
