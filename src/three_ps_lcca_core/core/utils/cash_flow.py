"""
Cash flow of the stage costs, by year from the base (year 0).

Event years come from the present worth factor functions' breakdowns
(year_to_pwf / *_breakdown), which list every year an item occurs. The factor
depends only on the year (r ** year), so it is stored once per year and every
item occurring that year is listed under it:

    year -> {"pwf": r ** year, "inflation_factor": (1 + i) ** year (5 decimals),
             "components": {item: cost per event at base-year prices}}

Each stage total is cost x spwf, so the cost per event is total / spwf. The cost
actually paid that year (inflated) is cost x inflation_factor, and its present
value is cost x pwf. At year 0 both factors are 1.
pwf is shown to 5 decimals, so the sum of cost x pwf matches the stage totals
to about that precision.
"""
from ..stage_cost.utils.present_worth_factor import sum_of_present_worth_factor, demolition_spwi


def build_cash_flow(stage_params, results):
    general = stage_params["general"]
    use = stage_params["stage_costs"]
    inflation = 1 + general["inflation_rate_percent"] / 100
    r = inflation / (1 + general["discount_rate_percent"] / 100)
    common = dict(
        inflation_rate=general["inflation_rate_percent"],
        discount_rate=general["discount_rate_percent"],
        analysis_period=general["analysis_period_years"],
        service_life=general["service_life_years"],
        construction_period=general["construction_period_months"] / 12,
    )
    demolition_months = stage_params["end_of_life_stage_costs"]["demolition_and_disposal"][
        "duration_in_months"
    ]
    dem = demolition_spwi(**common, demolition_duration_years=demolition_months / 12, debug=True)

    cash_flow = {}

    def add(block, years, spwf):
        if not spwf:
            return
        for items in block.values():
            for item, total in items.items():
                for year in years:
                    entry = cash_flow.setdefault(year, {
                        "pwf": round(r ** year, 5),
                        "inflation_factor": round(inflation ** year, 5),
                        "components": {},
                    })
                    entry["components"][item] = total / spwf

    # Initial stage: year 0, pwf 1
    add(results["initial_stage"], [0], 1)

    # Use stage: one spwf per interval, as in StageCostCalculator
    repair_interval = use["major"]["repair"]["interval_in_years"]
    bearing_interval = use["replacement_of_bearings"]["interval_in_years"]
    joint_interval = use["replacement_of_expansion_joints"]["interval_in_years"]
    intervals = {
        "routine_inspection_costs": use["routine"]["inspection"]["interval_in_years"],
        "periodic_maintenance": use["routine"]["maintenance"]["interval_in_years"],
        "periodic_carbon_costs": use["routine"]["maintenance"]["interval_in_years"],
        "major_inspection_costs": use["major"]["inspection"]["interval_in_years"],
        "major_repair_cost": repair_interval,
        "major_repair_material_carbon_emission_costs": repair_interval,
        "major_repair_vehicular_emission_costs": repair_interval,
        "major_repair_road_user_costs": repair_interval,
        "replacement_costs_for_bearings": bearing_interval,
        "vehicular_emission_costs_for_replacement_of_bearings": bearing_interval,
        "road_user_costs_for_replacement_of_bearings": bearing_interval,
        "replacement_costs_for_expansion_joints": joint_interval,
        "vehicular_emission_costs_for_replacement_of_expansion_joints": joint_interval,
        "road_user_costs_for_replacement_of_expansion_joints": joint_interval,
    }
    for category, items in results["use_stage"].items():
        for item, total in items.items():
            pwf = sum_of_present_worth_factor(
                **common, interval=intervals[item], demolition_duration=demolition_months / 12, debug=True
            )
            add({category: {item: total}}, pwf["breakdown"]["year_to_pwf"], pwf["total"])

    # Reconstruction (demolition + rebuild) at the end of each service life
    if "Note" not in results["reconstruction"]:
        add(results["reconstruction"], dem["reconstruction_demolition_breakdown"], dem["reconstruction_demolition"])

    # End of life: final demolition at the end of the analysis period
    add(results["end_of_life"], dem["final_demolition_breakdown"], dem["final_demolition"])

    return dict(sorted(cash_flow.items()))
