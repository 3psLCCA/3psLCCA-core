"""
Tables for stage cost v2 step 2 (stage costs), laid out as report/template/stage_cost_report.json.
stage_costs() fills a 'tables' dict with {"_notes": ..., "rows": [...]} per table;
report_data() builds the report page (written to report/stage_cost_report.json in debug mode).
"""

NOTES = {
    "inputs": "Prices applied to every event. Carbon cost per kg = social cost of carbon per tCO2e / 1000. Daily road user cost and daily vehicular emissions come from the road user cost calculation (or are entered directly). Time cost of loan per construction = initial construction cost x interest rate x construction period (years) x investment ratio.",
    "activities": "Present value of each activity = value of one event x SPWF (from the schedule report, after clashes are removed). Cost = cost per event x SPWF. Carbon Cost = kgCO2e per event x carbon cost per kg x SPWF. Road User Cost = daily road user cost x closure days x SPWF. Vehicular Emission Cost = daily vehicular emissions x closure days x carbon cost per kg x SPWF. Reconstruction uses the initial construction cost and kgCO2e; both demolitions use the demolition cost and kgCO2e.",
    "loan_and_scrap": "Time cost of loan applies to each construction (initial and reconstruction); scrap value (a credit, entered as >= 0) applies to each demolition. Present Value = Per Event x SPWF of that activity.",
    "stages": "Sum of each pillar per stage, as returned by the calculation. Economic = cost and time cost of loan, minus the scrap value; Environmental = material carbon and vehicular emission costs; Social = road user cost. Reconstruction is 0 when there is no reconstruction within the analysis period.",
}

FACTOR_DP = 6
DAYS_DP = 4
COST_DP = 2


def table(name, rows):
    return {"_notes": NOTES[name], "rows": rows}


def inputs_rows(general, carbon_cost_per_kg, daily_ruc, daily_emission_kg, loan, scrap):
    return [
        {"Param": "Social Cost of Carbon", "Key": "social_cost_of_carbon_per_tco2e",
         "Value": general["social_cost_of_carbon_per_tco2e"], "Unit": "Rs/tCO2e"},
        {"Param": "Carbon Cost per kg", "Key": "carbon_cost_per_kg",
         "Value": round(carbon_cost_per_kg, FACTOR_DP), "Unit": "Rs/kgCO2e"},
        {"Param": "Daily Road User Cost", "Key": "total_daily_ruc",
         "Value": round(daily_ruc, COST_DP), "Unit": "Rs/day"},
        {"Param": "Daily Vehicular Emissions", "Key": "total_emission_kgCO2e",
         "Value": round(daily_emission_kg, FACTOR_DP), "Unit": "kgCO2e/day"},
        {"Param": "Interest Rate", "Key": "interest_rate_percent",
         "Value": general["interest_rate_percent"], "Unit": "%"},
        {"Param": "Investment Ratio", "Key": "investment_ratio",
         "Value": general["investment_ratio"], "Unit": "-"},
        {"Param": "Time Cost of Loan per Construction", "Key": "time_cost_of_loan",
         "Value": round(loan, COST_DP), "Unit": "Rs"},
        {"Param": "Scrap Value per Demolition", "Key": "total_scrap_value_after_demolition",
         "Value": round(scrap, COST_DP), "Unit": "Rs"},
    ]


def activity_row(activity, cost, carbon_kg, closure_days, spwf, out):
    return {
        "Activity": activity, "Cost_per_Event": round(cost, COST_DP), "kgCO2e_per_Event": carbon_kg,
        "Closure_Days": None if closure_days is None else round(closure_days, DAYS_DP), "SPWF": round(spwf, FACTOR_DP),
        "Cost": round(out["cost"], COST_DP), "Carbon_Cost": round(out["carbon_cost"], COST_DP),
        "Road_User_Cost": round(out["road_user_cost"], COST_DP),
        "Vehicular_Emission_Cost": round(out["vehicular_emission_cost"], COST_DP),
    }


def loan_scrap_row(stage, item, activity, per_event, spwf):
    return {"Stage": stage, "Item": item, "Activity": activity, "Per_Event": round(per_event, COST_DP),
            "SPWF": round(spwf, FACTOR_DP), "Present_Value": round(per_event * spwf, COST_DP)}


def stage_rows(results):
    rows = []
    for stage, pillars in results.items():
        sums = {p: sum(pillars.get(p, {}).values()) for p in ("environmental", "social")}
        # The scrap value is a credit, so the stage total subtracts it
        economic = dict(pillars.get("economic", {}))
        scrap_value = economic.pop("total_scrap_value", 0)
        sums["economic"] = sum(economic.values()) - scrap_value
        rows.append({"Stage": stage, "Economic": round(sums["economic"], COST_DP),
                     "Environmental": round(sums["environmental"], COST_DP),
                     "Social": round(sums["social"], COST_DP), "Total": round(sum(sums.values()), COST_DP)})
    return rows


def report_data(tables):
    """The report page for the stage cost tables."""
    return {"report_title": "Stage Cost Report", "tables": tables}
