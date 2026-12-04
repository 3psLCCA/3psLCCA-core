"""
Stage cost v2, step 2: price each activity with its SPWF from step 1.
Returns stage -> economic / environmental / social -> key, the layout run_full_lcc_analysis returns.

For each activity, one event at base-year prices x SPWF:
    cost                     cost per event
    carbon_cost              kgCO2e per event x social cost of carbon / 1000
    road_user_cost           daily road user cost x closure days
    vehicular_emission_cost  daily vehicular emissions (kgCO2e) x closure days x social cost of carbon / 1000
Closure days are 0 for inspections and periodic maintenance, so they carry no road user cost.
"""

from .schedule import resolve_schedule
from .cost_report import table, inputs_rows, activity_row, loan_scrap_row, stage_rows


def activity_costs(cost, carbon_kg, closure_days, spwf, carbon_cost_per_kg, daily_ruc, daily_emission_kg):
    """Present value of every cost of one activity."""
    return {
        "cost": cost * spwf,
        "carbon_cost": carbon_kg * carbon_cost_per_kg * spwf,
        "road_user_cost": daily_ruc * closure_days * spwf,
        "vehicular_emission_cost": daily_emission_kg * closure_days * carbon_cost_per_kg * spwf,
    }


def stage_costs(stage_params, construction_costs, resolved=None, tables=None):
    """
    Stage costs by stage and pillar. 'resolved' is resolve_schedule(stage_params); computed when not given.
    If 'tables' is a dict, the report tables are added to it.
    """
    activities = (resolved or resolve_schedule(stage_params))["activities"]
    general = stage_params["general"]
    use = stage_params["stage_costs"]
    demolition = stage_params["end_of_life_stage_costs"]["demolition_and_disposal"]
    initial = construction_costs["initial_construction"]
    ruc = construction_costs["daily_road_user_cost_with_vehicular_emissions"]
    scrap = construction_costs["total_scrap_value_after_demolition"]
    loan = (initial["cost"] * general["interest_rate_percent"] / 100
            * general["construction_period_months"] / 12 * general["investment_ratio"])

    carbon_cost_per_kg = general["social_cost_of_carbon_per_tco2e"] / 1000
    daily_ruc = ruc["total_daily_ruc"]
    daily_emission_kg = ruc["total_carbon_emission"]["total_emission_kgCO2e"]
    activity_rows = []

    def price(activity, cost, carbon_kg=0):
        a = activities[activity]
        out = activity_costs(cost, carbon_kg, a["closure_days"], a["spwf"],
                             carbon_cost_per_kg, daily_ruc, daily_emission_kg)
        activity_rows.append(activity_row(activity, cost, carbon_kg, a["closure_days"], a["spwf"], out))
        return out

    def spwf(activity):
        return activities[activity]["spwf"]

    construction = price("initial_construction", initial["cost"], initial["emissions_in_kgCO2e"])
    rebuild_demolition = price("reconstruction_demolition", demolition["cost_per_demolition"],
                               demolition["kgCO2e_per_demolition"])
    rebuild = price("reconstruction", initial["cost"], initial["emissions_in_kgCO2e"])
    final_demolition = price("final_demolition", demolition["cost_per_demolition"], demolition["kgCO2e_per_demolition"])
    routine = price("routine_inspection", use["routine"]["inspection"]["cost_per_inspection"])
    maintenance = price("periodic_maintenance", use["routine"]["maintenance"]["cost_per_maintenance"],
                        use["routine"]["maintenance"]["kgCO2e_per_maintenance"])
    major_inspection = price("major_inspection", use["major"]["inspection"]["cost_per_inspection"])
    repair = price("major_repair", use["major"]["repair"]["cost_per_repair"], use["major"]["repair"]["kgCO2e_per_repair"])
    bearings = price("bearing_replacement", use["replacement_of_bearings"]["cost_per_replacement"])
    joints = price("expansion_joint_replacement", use["replacement_of_expansion_joints"]["cost_per_replacement"])

    results = {
        "initial_stage": {
            "economic": {
                "initial_construction_cost": construction["cost"],
                "time_cost_of_loan": loan * spwf("initial_construction"),
            },
            "environmental": {
                "initial_material_carbon_emission_cost": construction["carbon_cost"],
                "initial_vehicular_emission_cost": construction["vehicular_emission_cost"],
            },
            "social": {
                "initial_road_user_cost": construction["road_user_cost"],
            },
        },
        "use_stage": {
            "economic": {
                "routine_inspection_costs": routine["cost"],
                "periodic_maintenance": maintenance["cost"],
                "major_inspection_costs": major_inspection["cost"],
                "major_repair_cost": repair["cost"],
                "replacement_costs_for_bearings": bearings["cost"],
                "replacement_costs_for_expansion_joints": joints["cost"],
            },
            "environmental": {
                "periodic_carbon_costs": maintenance["carbon_cost"],
                "major_repair_material_carbon_emission_costs": repair["carbon_cost"],
                "major_repair_vehicular_emission_costs": repair["vehicular_emission_cost"],
                "vehicular_emission_costs_for_replacement_of_bearings": bearings["vehicular_emission_cost"],
                "vehicular_emission_costs_for_replacement_of_expansion_joints": joints["vehicular_emission_cost"],
            },
            "social": {
                "major_repair_road_user_costs": repair["road_user_cost"],
                "road_user_costs_for_replacement_of_bearings": bearings["road_user_cost"],
                "road_user_costs_for_replacement_of_expansion_joints": joints["road_user_cost"],
            },
        },
        "reconstruction": {
            "economic": {
                "total_demolition_and_disposal_costs": rebuild_demolition["cost"],
                "cost_of_reconstruction_after_demolition": rebuild["cost"],
                "total_scrap_value": scrap * spwf("reconstruction_demolition"),
                "time_cost_of_loan": loan * spwf("reconstruction"),
            },
            "environmental": {
                "carbon_costs_demolition_and_disposal": rebuild_demolition["carbon_cost"],
                "carbon_cost_of_reconstruction_after_demolition": rebuild["carbon_cost"],
                "demolition_vehicular_emission_cost": rebuild_demolition["vehicular_emission_cost"],
                "reconstruction_vehicular_emission_cost": rebuild["vehicular_emission_cost"],
            },
            "social": {
                "ruc_demolition": rebuild_demolition["road_user_cost"],
                "ruc_reconstruction": rebuild["road_user_cost"],
            },
        },
        "end_of_life": {
            "economic": {
                "total_demolition_and_disposal_costs": final_demolition["cost"],
                "total_scrap_value": scrap * spwf("final_demolition"),
            },
            "environmental": {
                "carbon_costs_demolition_and_disposal": final_demolition["carbon_cost"],
                "demolition_vehicular_emission_cost": final_demolition["vehicular_emission_cost"],
            },
            "social": {
                "ruc_demolition": final_demolition["road_user_cost"],
            },
        },
    }
    if not activities["reconstruction"]["years"]:
        results["reconstruction"] = {
            "Note": "No reconstruction within the analysis period; reconstruction costs are not applicable."}

    if tables is not None:
        tables["inputs"] = table("inputs", inputs_rows(general, carbon_cost_per_kg, daily_ruc,
                                                       daily_emission_kg, loan, scrap))
        tables["activities"] = table("activities", activity_rows)
        tables["loan_and_scrap"] = table("loan_and_scrap", [
            loan_scrap_row("initial_stage", "time_cost_of_loan", "initial_construction", loan,
                           spwf("initial_construction")),
            loan_scrap_row("reconstruction", "time_cost_of_loan", "reconstruction", loan, spwf("reconstruction")),
            loan_scrap_row("reconstruction", "total_scrap_value", "reconstruction_demolition", scrap,
                           spwf("reconstruction_demolition")),
            loan_scrap_row("end_of_life", "total_scrap_value", "final_demolition", scrap, spwf("final_demolition")),
        ])
        tables["stages"] = table("stages", stage_rows(results))
    return results
