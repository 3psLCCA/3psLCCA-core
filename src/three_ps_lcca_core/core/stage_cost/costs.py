"""
Stage costs: price each activity with its SPWF from the schedule.

How it works:
    1. event_values:    cost and kgCO2e of one event of each activity, from the input.
    2. costs_per_event: the value of one event of each activity, at base-year prices.
    3. calculate_stage_costs: each activity priced once (value of one event x its SPWF),
                        plus the cash flow when asked (cash_flow=True).
    4. LAYOUT:          which priced value goes to which output key. The output is filled
                        from this table, so the layout is written once, as data.

Every activity is priced as:
    cost                     cost per event x SPWF
    carbon_cost              kgCO2e per event x social cost of carbon / 1000 x SPWF
    road_user_cost           daily road user cost x closure days x SPWF
    vehicular_emission_cost  daily vehicular emissions (kgCO2e) x closure days
                             x social cost of carbon / 1000 x SPWF
Inspections and periodic maintenance do not close the bridge: no road user cost.

Constructions (initial and rebuild) also carry the time cost of loan. Demolitions
(before a rebuild and the final one) also carry the end-of-life routes reuse, scrap
and dumping, as entered x SPWF. The engine keeps their sign: the caller decides
whether to add or subtract them.

Nothing is stored between calls: every call works only from its arguments, and every
value is worked out from inputs and ruc, so no stale value can be passed in.
"""

from .schedule import schedule, closure_days
from ..utils.cash_flow import build_cash_flow

# End-of-life routes of the demolished material, at every demolition
ROUTES = ("reuse", "scrap", "dumping")


def route_keys(activity, kind):
    """Output keys of the routes at one demolition: kind "cost" -> reuse_cost, ...;
    kind "carbon_cost" -> reuse_carbon_cost, ..."""
    return {f"{route}_{kind}": (activity, f"{route}_{kind}") for route in ROUTES}


# Stage -> pillar -> output key -> (activity, priced value). Same keys as the old engine.
LAYOUT = {
    "initial_stage": {
        "economic": {
            "initial_construction_cost": ("initial_construction", "cost"),
            "time_cost_of_loan": ("initial_construction", "time_cost_of_loan"),
        },
        "environmental": {
            "initial_material_carbon_emission_cost": ("initial_construction", "carbon_cost"),
            "initial_vehicular_emission_cost": ("initial_construction", "vehicular_emission_cost"),
        },
        "social": {
            "initial_road_user_cost": ("initial_construction", "road_user_cost"),
        },
    },
    "use_stage": {
        "economic": {
            "routine_inspection_costs": ("routine_inspection", "cost"),
            "periodic_maintenance": ("periodic_maintenance", "cost"),
            "major_inspection_costs": ("major_inspection", "cost"),
            "major_repair_cost": ("major_repair", "cost"),
            "replacement_costs_for_bearings": ("bearing_replacement", "cost"),
            "replacement_costs_for_expansion_joints": ("expansion_joint_replacement", "cost"),
        },
        "environmental": {
            "periodic_carbon_costs": ("periodic_maintenance", "carbon_cost"),
            "major_repair_material_carbon_emission_costs": ("major_repair", "carbon_cost"),
            "major_repair_vehicular_emission_costs": ("major_repair", "vehicular_emission_cost"),
            "vehicular_emission_costs_for_replacement_of_bearings":
                ("bearing_replacement", "vehicular_emission_cost"),
            "vehicular_emission_costs_for_replacement_of_expansion_joints":
                ("expansion_joint_replacement", "vehicular_emission_cost"),
        },
        "social": {
            "major_repair_road_user_costs": ("major_repair", "road_user_cost"),
            "road_user_costs_for_replacement_of_bearings": ("bearing_replacement", "road_user_cost"),
            "road_user_costs_for_replacement_of_expansion_joints":
                ("expansion_joint_replacement", "road_user_cost"),
        },
    },
    "reconstruction": {
        "economic": {
            "demolition_cost": ("demolition", "cost"),
            **route_keys("demolition", "cost"),
            "cost_of_reconstruction_after_demolition": ("reconstruction", "cost"),
            "time_cost_of_loan": ("reconstruction", "time_cost_of_loan"),
        },
        "environmental": {
            "demolition_carbon_cost": ("demolition", "carbon_cost"),
            **route_keys("demolition", "carbon_cost"),
            "carbon_cost_of_reconstruction_after_demolition": ("reconstruction", "carbon_cost"),
            "demolition_vehicular_emission_cost": ("demolition", "vehicular_emission_cost"),
            "reconstruction_vehicular_emission_cost": ("reconstruction", "vehicular_emission_cost"),
        },
        "social": {
            "ruc_demolition": ("demolition", "road_user_cost"),
            "ruc_reconstruction": ("reconstruction", "road_user_cost"),
        },
    },
    "end_of_life": {
        "economic": {
            "demolition_cost": ("final_demolition", "cost"),
            **route_keys("final_demolition", "cost"),
        },
        "environmental": {
            "demolition_carbon_cost": ("final_demolition", "carbon_cost"),
            **route_keys("final_demolition", "carbon_cost"),
            "demolition_vehicular_emission_cost": ("final_demolition", "vehicular_emission_cost"),
        },
        "social": {
            "ruc_demolition": ("final_demolition", "road_user_cost"),
        },
    },
}


def event_values(inputs):
    """
    Activity -> (cost, kgCO2e) of one event, at base-year prices:

        {"initial_construction": (cost, kgCO2e), "reconstruction": ..., "demolition": ...,
         "final_demolition": ..., "routine_inspection": (cost, 0), ...}

    The rebuild uses the initial construction values; both demolitions use the demolition values.
    Inspections and replacements have no kgCO2e in the input, so theirs is 0.
    """
    construction = inputs["initial_stage"]["construction"]
    demolition = inputs["end_of_life"]["demolition"]
    use = inputs["use_stage"]
    maintenance = use["routine"]["maintenance"]
    repair = use["major"]["repair"]

    construction_event = (construction["cost"], construction["emissions_in_kgCO2e"])
    demolition_event = (demolition["cost"], demolition["emissions_in_kgCO2e"])
    return {
        "initial_construction": construction_event,
        "reconstruction": construction_event,
        "demolition": demolition_event,
        "final_demolition": demolition_event,
        "routine_inspection": (use["routine"]["inspection"]["cost_per_inspection"], 0),
        "periodic_maintenance": (maintenance["cost_per_maintenance"], maintenance["kgCO2e_per_maintenance"]),
        "major_inspection": (use["major"]["inspection"]["cost_per_inspection"], 0),
        "major_repair": (repair["cost_per_repair"], repair["kgCO2e_per_repair"]),
        "bearing_replacement": (use["replacement_of_bearings"]["cost_per_replacement"], 0),
        "expansion_joint_replacement": (use["replacement_of_expansion_joints"]["cost_per_replacement"], 0),
    }


def time_cost_of_loan(general, construction_cost):
    """
    Time cost of loan of one construction, at base-year prices:

        construction cost x interest rate x construction period (years) x investment ratio
    """
    interest = general["interest_rate_percent"] / 100
    construction_years = general["construction_period_months"] / 12
    return construction_cost * interest * construction_years * general["investment_ratio"]


def event_cost(cost, kgco2e, days_closed, carbon_cost_per_kg, daily_ruc, daily_emission_kg):
    """
    Value of one event of an activity, at base-year prices:

        {"cost": ..., "carbon_cost": ..., "road_user_cost": ..., "vehicular_emission_cost": ...}

    days_closed is None for activities that do not close the bridge.
    """
    days = days_closed if days_closed is not None else 0
    return {
        "cost": cost,
        "carbon_cost": kgco2e * carbon_cost_per_kg,
        "road_user_cost": daily_ruc * days,
        "vehicular_emission_cost": daily_emission_kg * days * carbon_cost_per_kg,
    }


def costs_per_event(inputs, ruc):
    """
    Activity -> value name -> value of one event, at base-year prices. The values are
    the ones LAYOUT names: event_cost for every activity, plus time_cost_of_loan for the
    two constructions and the routes (reuse_cost, reuse_carbon_cost, ...) for the two
    demolitions. The stage costs and the cash flow both use these.

    inputs: the clean copy from validate_input.
    ruc:    {"total_daily_ruc": ..., "total_carbon_emission": {"total_emission_kgCO2e": ...}},
            calculated (detailed mode) or entered (global mode).
    """
    general = inputs["general_parameters"]
    end_of_life = inputs["end_of_life"]
    carbon_cost_per_kg = general["social_cost_of_carbon_per_tco2e"] / 1000
    daily_ruc = ruc["total_daily_ruc"]
    daily_emission_kg = ruc["total_carbon_emission"]["total_emission_kgCO2e"]
    days = closure_days(inputs)

    values = {}
    for activity, (cost, kgco2e) in event_values(inputs).items():
        values[activity] = event_cost(cost, kgco2e, days[activity],
                                      carbon_cost_per_kg, daily_ruc, daily_emission_kg)

    loan = time_cost_of_loan(general, inputs["initial_stage"]["construction"]["cost"])
    for activity in ("initial_construction", "reconstruction"):
        values[activity]["time_cost_of_loan"] = loan

    for activity in ("demolition", "final_demolition"):
        for route in ROUTES:
            route_values = end_of_life[route]
            values[activity][f"{route}_cost"] = route_values["cost"]
            values[activity][f"{route}_carbon_cost"] = route_values["emissions_in_kgCO2e"] * carbon_cost_per_kg
    return values


def fill_stage(pillars, activity_values):
    """One stage of LAYOUT with the priced values: pillar -> output key -> value."""
    stage = {}
    for pillar, items in pillars.items():
        stage[pillar] = {}
        for key, (activity, value) in items.items():
            stage[pillar][key] = activity_values[activity][value]
    return stage


def costs_by_output_key(values):
    """Activity -> output key -> value of one event: LAYOUT's keys, without the stages."""
    per_event = {}
    for pillars in LAYOUT.values():
        for items in pillars.values():
            for key, (activity, value) in items.items():
                per_event.setdefault(activity, {})[key] = values[activity][value]
    return per_event


def calculate_stage_costs(inputs, ruc, detect_clashes=False, cash_flow=False):
    """
    Stage -> pillar -> output key -> present value, laid out as LAYOUT.
    reconstruction is {"Note": ...} when there is no rebuild within the analysis period.

    inputs, ruc:    as for costs_per_event.
    detect_clashes: passed to schedule; off by default.
    cash_flow:      also add "cash_flow" (utils/cash_flow.py), from the same schedule
                    and values, so they are worked out once. Off by default.

    Steps: the value of one event of each activity (costs_per_event) x its SPWF from the
    schedule, then fill LAYOUT from these values.
    """
    activities = schedule(inputs, detect_clashes)["activities"]
    values = costs_per_event(inputs, ruc)

    # Every activity priced once; the output only picks from these
    activity_values = {}
    for activity, event in values.items():
        spwf = activities[activity]["spwf"]
        # Present value = value of one event x SPWF of the years it happens in
        activity_values[activity] = {name: value * spwf for name, value in event.items()}

    # Lay out the priced values as stage -> pillar -> output key
    results = {stage: fill_stage(pillars, activity_values) for stage, pillars in LAYOUT.items()}
    if not activities["reconstruction"]["years"]:
        results["reconstruction"] = {
            "Note": "No reconstruction within the analysis period; reconstruction costs are not applicable."}
    if cash_flow:
        results["cash_flow"] = build_cash_flow(
            inputs["general_parameters"], activities, costs_by_output_key(values))
    return results
