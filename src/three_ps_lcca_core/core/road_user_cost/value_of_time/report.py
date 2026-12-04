"""
Tables for the value of time calculation, laid out as report/template/vot_calc_report.json.
calculate_additional_time_cost() fills a 'tables' dict with {"_notes": ..., "rows": [...]} per table;
write_report() writes them to report/vot_calc_report.json.
"""

import json
import os

NOTES = {
    "inputs": "Route lane class and additional travel time caused by the detour. Additional travel time in minutes is divided by 60 to obtain Additional Hours. Base hourly travel time values and average vehicle occupancies are taken from IRC SP 30:2019 Tables 6 & 7.",
    "vot_by_vehicle": "Daily Value of Time cost per vehicle class (Rs/day). Adjusted VOT (Rs/hr) = Base VOT (Rs/hr) × WPI Factor. Daily VOT Cost = Adjusted VOT × Additional Hours × Occupancy (persons/vehicle) × ADT (vehicles/day).",
    "final_vot_per_day": "Total daily Value of Time cost (Rs/day) summed across all vehicle classes. This total is added directly into the daily Road User Cost.",
}

HOURS_DP = 6  # detours are often under a minute (around 0.01 hr)
RATE_DP = 4   # Rs/hr; truck rates are Rs/day / 24
COST_DP = 2


def table(name, rows):
    return {"_notes": NOTES[name], "rows": rows}


def inputs_rows(road, hours):
    return [
        {"Param": "Alternate Road Lane Type", "Key": "alternate_road_lane_type",
         "Value": road["alternate_road_lane_type"], "Unit": "-"},
        {"Param": "Additional Travel Time", "Key": "additional_travel_time_min",
         "Value": road["additional_travel_time_min"], "Unit": "min"},
        {"Param": "Additional Travel Time (Hours)", "Key": "additional_hours",
         "Value": round(hours, HOURS_DP), "Unit": "hr"},
    ]


def vehicle_row(vehicle, adt, occupancy, base, wpi, adj, hours, cost):
    return {
        "Vehicle": vehicle, "ADT": adt, "Occupancy": occupancy, "Base_VOT_per_hr": round(base, RATE_DP),
        "WPI_Factor": wpi, "Adj_VOT_per_hr": round(adj, RATE_DP), "Add_Hours": round(hours, HOURS_DP),
        "Daily_VOT_Cost": round(cost, COST_DP),
    }


def final_rows(total_adt, hours, total):
    return [{"Total_ADT": total_adt, "Additional_Hours": round(hours, HOURS_DP),
             "Total_VOT_Rs_per_day": round(total, COST_DP)}]


def write_report(tables, path=os.path.join("report", "vot_calc_report.json")):
    """Write the value of time tables collected during the calculation to one report file."""
    data = {"report_title": "Value of Time (VOT) Calculation Report", "tables": tables}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
