"""
Cash flow of the stage costs, by year from the base (year 0).

Event years come from the conflict-free schedule (resolve_schedule): only the years
each activity is kept are listed. Each cost is stored once, under its activity, and
each year lists the activities that occur in it:

    {"all_components": {activity: {item: cost per event at base-year prices}},
     "years": {year: {"pwf": r ** year, "inflation_factor": (1 + i) ** year (5 decimals),
                      "activities": [activity, ...]}}}

Each stage total is cost x spwf of its activity, so the cost per event is total / spwf.
The cost actually paid that year (inflated) is cost x inflation_factor, and its present
value is cost x pwf. At year 0 both factors are 1.
pwf is shown to 5 decimals, so the sum of cost x pwf matches the stage totals
to about that precision.
"""

# Stage -> result key -> activity it is priced from (stage_cost_v2/costs.py)
ACTIVITY = {
    "initial_stage": {
        "initial_construction_cost": "initial_construction",
        "time_cost_of_loan": "initial_construction",
        "initial_material_carbon_emission_cost": "initial_construction",
        "initial_vehicular_emission_cost": "initial_construction",
        "initial_road_user_cost": "initial_construction",
    },
    "use_stage": {
        "routine_inspection_costs": "routine_inspection",
        "periodic_maintenance": "periodic_maintenance",
        "periodic_carbon_costs": "periodic_maintenance",
        "major_inspection_costs": "major_inspection",
        "major_repair_cost": "major_repair",
        "major_repair_material_carbon_emission_costs": "major_repair",
        "major_repair_vehicular_emission_costs": "major_repair",
        "major_repair_road_user_costs": "major_repair",
        "replacement_costs_for_bearings": "bearing_replacement",
        "vehicular_emission_costs_for_replacement_of_bearings": "bearing_replacement",
        "road_user_costs_for_replacement_of_bearings": "bearing_replacement",
        "replacement_costs_for_expansion_joints": "expansion_joint_replacement",
        "vehicular_emission_costs_for_replacement_of_expansion_joints": "expansion_joint_replacement",
        "road_user_costs_for_replacement_of_expansion_joints": "expansion_joint_replacement",
    },
    "reconstruction": {
        "total_demolition_and_disposal_costs": "demolition",
        "cost_of_reconstruction_after_demolition": "reconstruction",
        "total_scrap_value": "demolition",
        "time_cost_of_loan": "reconstruction",
        "carbon_costs_demolition_and_disposal": "demolition",
        "carbon_cost_of_reconstruction_after_demolition": "reconstruction",
        "demolition_vehicular_emission_cost": "demolition",
        "reconstruction_vehicular_emission_cost": "reconstruction",
        "ruc_demolition": "demolition",
        "ruc_reconstruction": "reconstruction",
    },
    "end_of_life": {
        "total_demolition_and_disposal_costs": "final_demolition",
        "total_scrap_value": "final_demolition",
        "carbon_costs_demolition_and_disposal": "final_demolition",
        "demolition_vehicular_emission_cost": "final_demolition",
        "ruc_demolition": "final_demolition",
    },
}


def build_cash_flow(stage_params, results, resolved):
    """resolved: resolve_schedule(stage_params); results: the stage costs."""
    general = stage_params["general"]
    inflation = 1 + general["inflation_rate_percent"] / 100
    r = inflation / (1 + general["discount_rate_percent"] / 100)
    activities = resolved["activities"]

    all_components = {}
    for stage, activity_of in ACTIVITY.items():
        if "Note" in results[stage]:
            continue
        for items in results[stage].values():
            for item, total in items.items():
                name = activity_of[item]
                spwf = activities[name]["spwf"]
                if spwf:
                    all_components.setdefault(name, {})[item] = total / spwf

    years = {}
    for name in all_components:
        for year in activities[name]["years"]:
            years.setdefault(year, {
                "pwf": round(r ** year, 5),
                "inflation_factor": round(inflation ** year, 5),
                "activities": [],
            })["activities"].append(name)

    return {"all_components": all_components, "years": dict(sorted(years.items()))}
