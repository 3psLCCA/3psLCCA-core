"""
Tables for the accident cost calculation, laid out as report/template/accident_calc_report.json.
accident_cost() fills a 'tables' dict with {"_notes": ..., "rows": [...]} per table;
write_report() writes them to report/accident_calc_report.json.
"""

import json
import os

NOTES = {
    "inputs": "Exposure inputs for daily accident estimation. Total Daily Accidents = (Crash Rate × Work Zone Multiplier × Additional Reroute Distance) / 1,000,000. Base human injury costs and vehicle damage costs are taken from IRC SP 30:2019 Tables 8 & 9.",
    "human_cost_by_severity": "Human accident cost by severity level (INR/day). Accident Count = Total Daily Accidents × (Severity % / 100). Adjusted Cost = Base Cost (Table 8) × WPI Factor for that severity. Total Human Cost = Accident Count × Adjusted Cost.",
    "vehicle_damage_by_vehicle": "Vehicle property damage cost by vehicle class (INR/day). Accident Count = Total Daily Accidents × (Accident Share % / 100); missing accident share defaults to 0%. Deluxe buses use ordinary bus damage rates. Adjusted Damage Cost = Base Damage Cost (Table 9) × Property Damage WPI Factor. Total Damage Cost = Accident Count × Adjusted Damage Cost.",
    "final_accident_cost_per_day": "Total daily Accident Cost (INR/day) = Human Cost (sum across severities) + Vehicle Damage Cost (sum across vehicle classes). This total is added directly into the daily Road User Cost.",
}

COUNT_DP = 8  # daily accident counts are small (around 1e-4)
COST_DP = 2
WPI_DP = 4


def table(name, rows):
    return {"_notes": NOTES[name], "rows": rows}


def inputs_rows(road, total_daily_accidents):
    return [
        {"Param": "Additional Reroute Distance", "Key": "additional_reroute_distance_km",
         "Value": road["additional_reroute_distance_km"], "Unit": "km"},
        {"Param": "Crash Rate", "Key": "crash_rate_accidents_per_million_road_km_per_day",
         "Value": road["crash_rate_accidents_per_million_road_km_per_day"], "Unit": "accidents / 10^6 km / day"},
        {"Param": "Work Zone Multiplier", "Key": "work_zone_multiplier",
         "Value": road["work_zone_multiplier"], "Unit": "-"},
        {"Param": "Total Daily Accidents", "Key": "calculated_total_daily_accidents",
         "Value": round(total_daily_accidents, COUNT_DP), "Unit": "accidents/day"},
    ]


def human_row(severity, pct, count, base, wpi, adj, total):
    return {
        "Severity": severity, "Severity_Pct": pct, "Accident_Count": round(count, COUNT_DP),
        "Base_Cost": base, "WPI_Factor": round(wpi, WPI_DP), "Adj_Cost": round(adj, COST_DP), "Total_Human_Cost": round(total, COST_DP),
    }


def damage_row(vehicle, adt, pct, count, base, wpi, adj, total):
    return {
        "Vehicle": vehicle, "ADT": adt, "Accident_Share_Pct": pct, "Accident_Count": round(count, COUNT_DP),
        "Base_Damage_Cost": base, "WPI_Factor": round(wpi, WPI_DP), "Adj_Damage_Cost": round(adj, COST_DP),
        "Total_Damage_Cost": round(total, COST_DP),
    }


def final_rows(total_daily_accidents, human, damage):
    return [{
        "Total_Daily_Accidents": round(total_daily_accidents, COUNT_DP),
        "Human_Cost_INR_per_day": round(human, COST_DP),
        "Vehicle_Damage_Cost_INR_per_day": round(damage, COST_DP),
        "Total_Accident_Cost_INR_per_day": round(human + damage, COST_DP),
    }]


def write_report(tables, path=os.path.join("report", "accident_calc_report.json")):
    """Write the accident tables collected during the calculation to one report file."""
    data = {"report_title": "Accident Cost Calculation Report", "tables": tables}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
