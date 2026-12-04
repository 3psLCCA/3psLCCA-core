"""
Tables for the vehicle carbon emission calculation, laid out as report/template/carbon_calc_report.json.
calculate_total_carbon_emission() fills a 'tables' dict with {"_notes": ..., "rows": [...]} per table;
write_report() writes them to report/carbon_calc_report.json.
"""

import json
import os

NOTES = {
    "inputs": "Extra distance each vehicle travels per day because of the detour. Emission factors (kgCO2e/km) are given per vehicle class in the traffic input.",
    "emission_by_vehicle": "Daily carbon emission per vehicle class (kgCO2e/day). Daily Emission = ADT (vehicles/day) × Emission Factor (kgCO2e/km) × Additional Reroute Distance (km). Vehicle classes without a numeric ADT or emission factor are left out.",
    "final_emission_per_day": "Total daily vehicle carbon emission (kgCO2e/day) summed across the vehicle classes above. It is priced with the social cost of carbon in the stage costs.",
}

EMISSION_DP = 4


def table(name, rows):
    return {"_notes": NOTES[name], "rows": rows}


def inputs_rows(distance_km):
    return [
        {"Param": "Additional Reroute Distance", "Key": "additional_reroute_distance_km",
         "Value": distance_km, "Unit": "km"},
    ]


def vehicle_row(vehicle, adt, factor, distance_km, emission):
    return {"Vehicle": vehicle, "ADT": adt, "Emission_Factor_kgCO2e_per_km": factor,
            "Distance_km": distance_km, "Daily_Emission_kgCO2e": round(emission, EMISSION_DP)}


def final_rows(total_adt, distance_km, total):
    return [{"Total_ADT": total_adt, "Distance_km": distance_km,
             "Total_Emission_kgCO2e_per_day": round(total, EMISSION_DP)}]


def write_report(tables, path=os.path.join("report", "carbon_calc_report.json")):
    """Write the carbon emission tables collected during the calculation to one report file."""
    data = {"report_title": "Vehicle Carbon Emission Calculation Report", "tables": tables}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
