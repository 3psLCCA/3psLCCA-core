"""general_parameters: the project values used by every stage."""
from three_ps_lcca_core.inputs.input_validation import number, yes_no


GENERAL_PARAMETERS = {
    "service_life_years": number(above=0),
    "analysis_period_years": number(above=0),
    "discount_rate_percent": number(min=0),
    "inflation_rate_percent": number(min=0),
    "interest_rate_percent": number(min=0),
    "investment_ratio": number(min=0, max=1),
    # Project currency per tonne CO2e: every emissions_in_kgCO2e is priced as kg / 1000 x this.
    # May be negative: some country values are below 0
    "social_cost_of_carbon_per_tco2e": number(),
    "construction_period_months": number(min=0),
    "use_global_road_user_calculations": yes_no(),
}


def check_general_parameters(general):
    if general["construction_period_months"] > general["analysis_period_years"] * 12:
        return [("construction_period_months", "cannot be longer than the analysis period")]
    return []
