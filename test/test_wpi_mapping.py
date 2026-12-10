"""Check that each cost uses the correct WPI cell.

The WPI is a grid of 16 fields x 8 vehicles. Each cell has a different number, 1 to 128,
filled row by row: petrol is 1-8, diesel is 9-16, ... vot_cost is 121-128.
All base values (IRC table values, prices, counts) are set to 1, so each cost equals
the WPI number that the code used. The number tells which cell the code read.

Run with "pytest -s test/test_wpi_mapping.py" to see the table.
"""

from dataclasses import fields

import pytest

from three_ps_lcca_core.core import standard_keys as c
from three_ps_lcca_core.core.road_user_cost.accident_cost import core as accident_core
from three_ps_lcca_core.core.road_user_cost.value_of_time import main as vot_main
from three_ps_lcca_core.core.road_user_cost.vehicle_operation_cost.utils import IRCSP302019TableC1 as tableC1
from three_ps_lcca_core.core.road_user_cost.vehicle_operation_cost.utils import c_wpi_adjustment
from three_ps_lcca_core.core.road_user_cost.vehicle_operation_cost.utils.constants import vehicle_type_list
from three_ps_lcca_core.inputs.wpi import VehicleWPI, WPIBlock, WPIMetaData

FIELDS = [f.name for f in fields(VehicleWPI)]
VEHICLES = [f.name for f in fields(WPIBlock)]


def cell(field, vehicle):
    """The number in the WPI grid for one field and one vehicle."""
    return FIELDS.index(field) * len(VEHICLES) + VEHICLES.index(vehicle) + 1


WPI = WPIMetaData.from_dict({
    "year": 2024,
    "WPI": {v: {f: float(cell(f, v)) for f in FIELDS} for v in VEHICLES},
}).to_dict()

# Known sharing: the code uses the ordinary bus row for deluxe buses here.
# VOC has one "buses" type, and it uses the ordinary bus row.
BORROWED = {("accident property_damage", c.D_BUSES): c.O_BUSES}


# ---------------------------------------------------------------------------
# Run each cost with all base values set to 1
# ---------------------------------------------------------------------------

def voc_input():
    """VOC model output with all base values chosen so that each base cost is 1."""
    distance = {
        "tyre_life": {c.VALUE: 1},
        "fuel_consumption": {c.PETROL: 1000, c.DIESEL: 1000},  # / 1000 in the code
        c.ENGINE_OIL: {c.VALUE: 1000},  # / 1000 in the code
        c.OTHER_OIL: {c.VALUE: 10000},  # / 10000 in the code
        c.GREASE: {c.VALUE: 10000},  # / 10000 in the code
        c.SP: {c.IT: 1, c.ET: 1},
        "maintenance_labour": {c.VALUE: 1},
    }
    time = {
        "fixed_cost": {c.IT: 1, c.ET: 1},
        "depreciation_cost": {c.IT: 1, c.ET: 1},
        "crew_cost": {c.VALUE: 1},
        "passenger_time_cost": {c.VALUE: 1},
        "commodity_holding_cost": {c.VALUE: 1},
    }
    summary = {"distance_related": distance, "time_related": time}
    return {vt: {"VOC_summary": summary} for vt in vehicle_type_list}


def run_voc(monkeypatch, petrol_share, diesel_share):
    """Run the VOC WPI step. The fuel cost uses the petrol and diesel shares given."""
    ones = {c.IT: 1, c.ET: 1}
    products = [c.PETROL, c.DIESEL, c.ENGINE_OIL, c.OTHER_OIL, c.GREASE]
    monkeypatch.setattr(tableC1, "new_tyres_costs",
                        {vt: {**ones, c.NUMBER_OF_WHEELS: 1} for vt in vehicle_type_list})
    monkeypatch.setattr(tableC1, "petroleum_products_costs", {p: ones for p in products})
    monkeypatch.setattr(c_wpi_adjustment, "petrolToDieselRatio",
                        {vt: {c.PETROL: petrol_share, c.DIESEL: diesel_share} for vt in vehicle_type_list})
    return c_wpi_adjustment.VOCPostProcessor(WPI).process(voc_input())


def voc_rows(monkeypatch):
    """Rows of (use, WPI field, {vehicle: number used}) for VOC."""
    petrol_run = run_voc(monkeypatch, 1, 0)
    diesel_run = run_voc(monkeypatch, 0, 1)
    uses = [  # (use, WPI field, run, "distanceCost" or "timeCost", component)
        ("VOC fuel (petrol part)", c.PETROL, petrol_run, "distanceCost", "fuel_cost"),
        ("VOC fuel (diesel part)", c.DIESEL, diesel_run, "distanceCost", "fuel_cost"),
        ("VOC engine_oil", c.ENGINE_OIL, petrol_run, "distanceCost", c.ENGINE_OIL),
        ("VOC other_oil", c.OTHER_OIL, petrol_run, "distanceCost", c.OTHER_OIL),
        ("VOC grease", c.GREASE, petrol_run, "distanceCost", c.GREASE),
        ("VOC tyre_cost", "tyre_cost", petrol_run, "distanceCost", "tyre_cost"),
        ("VOC spare_parts", c.SP, petrol_run, "distanceCost", c.SP),
        ("VOC maintenance_labour", c.SP, petrol_run, "distanceCost", "maintenance_labour"),
        ("VOC fixed_cost", "fixed_depreciation", petrol_run, "timeCost", "fixed_cost"),
        ("VOC depreciation_cost", "fixed_depreciation", petrol_run, "timeCost", "depreciation_cost"),
        ("VOC commodity_holding_cost", "commodity_holding_cost", petrol_run, "timeCost", "commodity_holding_cost"),
        ("VOC passenger_time_cost", "passenger_cost", petrol_run, "timeCost", "passenger_time_cost"),
        ("VOC crew_cost", "crew_cost", petrol_run, "timeCost", "crew_cost"),
    ]
    rows = []
    for use, field, run, group, component in uses:
        used = {}
        for vt in vehicle_type_list:
            result = run[group][vt][component]
            value = result[c.IT] if c.IT in result else result[c.VALUE]
            # VOC has one bus type; show it in the ordinary bus column
            column = c.O_BUSES if vt == c.BUSES else vt
            used[column] = value
        rows.append((use, field, used))
    return rows


def accident_rows(monkeypatch):
    """Rows for accident costs. One vehicle at a time with a 100% share, so the cost is one cell."""
    monkeypatch.setattr(accident_core, "table8_Economic_Cost_for_Different_Type_of_Accidents",
                        lambda: {"fatal": 1, "major": 1, "minor": 1})
    monkeypatch.setattr(accident_core, "table9_Economic_Cost_of_Quantum_of_Vehicle_Damage_due_to_Accidents",
                        lambda: {v: 1 for v in VEHICLES})
    # 1e6 accidents per million km x 1 km x 1 = 1 accident per day
    road = {"additional_reroute_distance_km": 1, "work_zone_multiplier": 1,
            "crash_rate_accidents_per_million_road_km_per_day": 1_000_000}
    rows = []
    for severity in ["fatal", "major", "minor"]:
        used = {}
        for v in VEHICLES:
            traffic = {"road_and_detour": road,
                       "vehicle_data": {v: {"vehicles_per_day": 1, "accident_share_percent": 100}},
                       "accident_severity_distribution": {f"{severity}_percent": 100}}
            used[v] = accident_core.accident_cost(traffic, WPI)["human_cost_INR_per_day"]
        rows.append((f"accident {severity}", severity, used))

    used = {}
    for v in VEHICLES:
        traffic = {"road_and_detour": road,
                   "vehicle_data": {v: {"vehicles_per_day": 1, "accident_share_percent": 100}},
                   "accident_severity_distribution": {}}
        used[v] = accident_core.accident_cost(traffic, WPI)["vehicle_damage_cost_INR_per_day"]
    rows.append(("accident property_damage", "property_damage", used))
    return rows


def vot_rows(monkeypatch):
    """Rows for value of time. One vehicle at a time, 1 vehicle, 1 person, 60 minutes."""
    monkeypatch.setattr(vot_main.IRC, "valueofTravelTime", lambda lane: {v: 1 for v in VEHICLES})
    monkeypatch.setattr(vot_main.IRC, "average_occupancy", lambda: {v: 1 for v in VEHICLES})
    used = {}
    for v in VEHICLES:
        traffic = {"vehicle_data": {v: {"vehicles_per_day": 1}},
                   "road_and_detour": {"alternate_road_lane_type": "2L", "additional_travel_time_min": 60}}
        used[v] = vot_main.calculate_additional_time_cost(traffic, WPI)["total_Cost"]
    return [("VOT", "vot_cost", used)]


# ---------------------------------------------------------------------------
# Table and check
# ---------------------------------------------------------------------------

def expected_cell(use, field, vehicle):
    """The WPI number that this use should read for this vehicle."""
    row_vehicle = BORROWED.get((use, vehicle), vehicle)
    return cell(field, row_vehicle)


def wpi_grid_text():
    """The input WPI grid as text."""
    lines = [f"{'WPI input':<24}" + "".join(f"{v:>15}" for v in VEHICLES)]
    for f in FIELDS:
        lines.append(f"{f:<24}" + "".join(f"{cell(f, v):>15}" for v in VEHICLES))
    return "\n".join(lines)


def mapping_text(rows):
    """Table of the WPI number used per cost and vehicle. Marks: ! wrong, * borrowed row, - not used."""
    lines = [f"{'cost (WPI field)':<52}" + "".join(f"{v:>15}" for v in VEHICLES)]
    for use, field, used in rows:
        cells = []
        for v in VEHICLES:
            if v not in used:
                cells.append(f"{'-':>15}")
                continue
            number = used[v]
            mark = ""
            if number != expected_cell(use, field, v):
                mark = " !"
            elif number != cell(field, v):
                mark = " *"
            cells.append(f"{number:g}{mark}".rjust(15))
        lines.append(f"{use + ' (' + field + ')':<52}" + "".join(cells))
    legend = "! = wrong cell   * = uses the row of another vehicle (known)   - = not used"
    return "\n".join(lines + [legend])


def test_each_cost_uses_the_correct_wpi_cell(monkeypatch):
    rows = voc_rows(monkeypatch) + accident_rows(monkeypatch) + vot_rows(monkeypatch)
    table = mapping_text(rows)
    print("\n" + wpi_grid_text() + "\n\n" + table)

    wrong = [(use, v, used[v]) for use, field, used in rows
             for v in used if used[v] != pytest.approx(expected_cell(use, field, v))]
    assert not wrong, f"Wrong WPI cells: {wrong}\n{table}"


def test_each_wpi_field_is_used():
    used_fields = {"petrol", "diesel", "engine_oil", "other_oil", "grease", "tyre_cost", "spare_parts",
                   "fixed_depreciation", "commodity_holding_cost", "passenger_cost", "crew_cost",
                   "fatal", "major", "minor", "property_damage", "vot_cost"}
    assert used_fields == set(FIELDS), "A WPI field is not checked by the mapping test"
