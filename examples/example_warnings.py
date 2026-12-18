"""
Warnings example
----------------
Runs the analysis with odd (but valid) values, so that as many warnings as
possible show up. The run still succeeds: a warning does not stop it.

Each change below gives one warning. Two warnings cannot be shown here:
- work_zone_multiplier above 3: it is the opposite of below 1, so only one fits.
  Change 0.5 to 5 to see it.
- bus diesel and tyre life below 0: these need a road so steep that the
  speed goes below 0 first, and that is an error, not a warning.

Run from the project root:
    python examples/example_warnings.py
"""

import copy
import json

from three_ps_lcca_core import run_full_lcc_analysis

from Input import Input
from wpi import wpi

data = copy.deepcopy(Input)
use_stage = data["use_stage"]
road = data["traffic_and_road_data"]["road_and_detour"]
vehicles = data["traffic_and_road_data"]["vehicle_data"]

# 1. Repair takes longer than its interval (1000 months > 60 years)
use_stage["major"]["repair"]["duration_in_months"] = 1000

# 2-6. Intervals not shorter than the service life (100 years): these never happen
use_stage["routine"]["inspection"]["interval_in_years"] = 100
use_stage["routine"]["maintenance"]["interval_in_years"] = 100
use_stage["major"]["inspection"]["interval_in_years"] = 100
use_stage["replacement_of_bearings"]["interval_in_years"] = 100
use_stage["replacement_of_expansion_joints"]["interval_in_years"] = 100

# 7. Hourly capacity differs from the standard for the lane type
#    (Input already has 1900 against 2400 for 2L)

# 8. Work zone lowers the accident cost
road["work_zone_multiplier"] = 0.5

# 9. A wide road makes the bus other oil equation go below 0
road["carriage_width_in_m"] = 20
road["road_roughness_mm_per_km"] = 500

# 10-11. A high power weight ratio makes the HCV and MCV diesel equations go below 0
vehicles["hcv"]["power_weight_ratio"] = 40
vehicles["mcv"]["vehicles_per_day"] = 10
vehicles["mcv"]["power_weight_ratio"] = 40

# 12. WPI year missing (it is metadata only)
wpi_without_year = copy.deepcopy(wpi)
del wpi_without_year["year"]

output = run_full_lcc_analysis(data, wpi=wpi_without_year)
print("success:", output["success"])
print("errors:", json.dumps(output["errors"], indent=2))
print(f"warnings ({len(output['warnings'])}):")
for number, message in enumerate(output["warnings"], start=1):
    print(f"{number:2}. {message}")
