"""Integrity tests for the value of time calculation and its report tables.

Expected values are worked out here from IRC SP 30:2019 Tables 6 & 7 (restated below),
never by calling the code under test.

    Additional hours = additional travel time (min) / 60
    Daily VOT cost   = sum over vehicles: Table 6/7 VOT x WPI[vehicle].vot_cost x hours x occupancy x ADT
    Goods vehicles: Table 7 gives Rs/day, used as Rs/hr = value / 24, occupancy 1.
"""

import copy
import json
import os
from pathlib import Path

import pytest

from three_ps_lcca_core.core.road_user_cost.value_of_time.main import calculate_additional_time_cost
from three_ps_lcca_core.core.road_user_cost.value_of_time.report import write_report
from three_ps_lcca_core.core.road_user_cost.main import calculate_road_user_costs

TEMPLATE = Path(__file__).resolve().parents[1] / "report" / "template" / "vot_calc_report.json"

VEHICLES = ["small_cars", "big_cars", "two_wheelers", "ordinary_buses", "deluxe_buses", "lcv", "mcv", "hcv"]

# IRC SP 30:2019 Table 6 (Rs/hr) and Table 7 (goods vehicles, Rs/day / 24) by velocity class
VOT_SL_IL = {"small_cars": 98.5, "big_cars": 98.5, "two_wheelers": 41.3, "ordinary_buses": 27.2,
             "deluxe_buses": 0, "lcv": 101.6 / 24, "mcv": 0, "hcv": 278.8 / 24}
VOT_2L = {"small_cars": 117.30, "big_cars": 117.30, "two_wheelers": 60.10, "ordinary_buses": 73.20,
          "deluxe_buses": 81.60, "lcv": 109.5 / 24, "mcv": 625.4 / 24, "hcv": 333.6 / 24}
VOT_MULTI = {"small_cars": 0, "big_cars": 0, "two_wheelers": 0, "ordinary_buses": 0,
             "deluxe_buses": 0, "lcv": 228 / 24, "mcv": 2606 / 24, "hcv": 1654.8 / 24}
VOT_BY_LANE = {"SL": VOT_SL_IL, "IL": VOT_SL_IL, "2L": VOT_2L, "2L_1W": VOT_MULTI, "3L_1W": VOT_MULTI,
               "4L": VOT_MULTI, "6L": VOT_MULTI, "8L": VOT_MULTI,
               "EW4": VOT_MULTI, "EW6": VOT_MULTI, "EW8": VOT_MULTI}
# Average occupancy (persons/vehicle); goods vehicles count as 1
OCCUPANCY = {"small_cars": 3.23, "big_cars": 4.28, "two_wheelers": 1.71, "ordinary_buses": 30.0,
             "deluxe_buses": 40.0, "lcv": 1, "mcv": 1, "hcv": 1}

# Distinct factors per vehicle so a wrong lookup changes the answer.
VOT_WPI = {v: round(1.1 + 0.1 * i, 2) for i, v in enumerate(VEHICLES)}
WPI = {"year": 2024, "WPI": {v: {"vot_cost": VOT_WPI[v], "property_damage": 9.99} for v in VEHICLES}}
ADT = {v: 100 * (i + 1) for i, v in enumerate(VEHICLES)}


def traffic_input(lane="2L", minutes=15.0, adt=ADT):
    return {
        "vehicle_data": {v: {"vehicles_per_day": adt[v]} for v in adt},
        "road_and_detour": {"alternate_road_lane_type": lane, "additional_travel_time_min": minutes},
    }


def expected(lane="2L", minutes=15.0, adt=ADT):
    hours = minutes / 60
    return hours, {v: VOT_BY_LANE[lane][v] * VOT_WPI[v] * hours * OCCUPANCY[v] * adt[v] for v in adt}


# ---------------------------------------------------------------------------
# 1. Result
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("lane", list(VOT_BY_LANE))
@pytest.mark.parametrize("minutes", [15.0, 0.525])
def test_result_matches_hand_computation(lane, minutes):
    out = calculate_additional_time_cost(traffic_input(lane, minutes), WPI)
    _, cost = expected(lane, minutes)
    assert out["unit"] == "Rs./day"
    assert out["total_Cost"] == pytest.approx(sum(cost.values()), rel=1e-12)


def test_literal_example():
    # 2L, 15 min = 0.25 hr; VOT x WPI x 0.25 x occupancy x ADT:
    # small 117.3*1.1*3.23*100 = 10419.1725      big  117.3*1.2*4.28*200 = 30122.64
    # 2W    60.1*1.3*1.71*300  = 10020.1725      ob   73.2*1.4*30*400    = 307440
    # db    81.6*1.5*40*500    = 612000          lcv  109.5/24*1.6*600   = 1095
    # mcv   625.4/24*1.7*700   = 7752.354167     hcv  333.6/24*1.8*800   = 5004   (each x 0.25)
    out = calculate_additional_time_cost(traffic_input(), WPI)
    assert round(out["total_Cost"], 2) == 983853.34


def test_zero_travel_time_gives_zero():
    assert calculate_additional_time_cost(traffic_input(minutes=0.0), WPI)["total_Cost"] == 0


def test_unknown_vehicle_raises():
    ti = traffic_input()
    ti["vehicle_data"]["tractor"] = {"vehicles_per_day": 10}
    with pytest.raises(ValueError, match="Unknown vehicle type"):
        calculate_additional_time_cost(ti, WPI)


def test_missing_wpi_raises():
    wpi = copy.deepcopy(WPI)
    del wpi["WPI"]["hcv"]["vot_cost"]
    with pytest.raises(ValueError, match="Missing WPI factor"):
        calculate_additional_time_cost(traffic_input(), wpi)


# ---------------------------------------------------------------------------
# 2. Report tables
# ---------------------------------------------------------------------------
# (lane, minutes): a round case and the example's values, whose hours need 6 decimals (0.00875 hr)
CASES = {"round": ("2L", 15.0), "example": ("2L", 0.525), "sl": ("SL", 7.0)}


@pytest.fixture(params=list(CASES))
def case(request):
    args = CASES[request.param]
    t = {}
    calculate_additional_time_cost(traffic_input(*args), WPI, t)
    return args, t


@pytest.fixture
def tables(case):
    return case[1]


def test_tables_do_not_change_result():
    t = {}
    assert calculate_additional_time_cost(traffic_input(), WPI, t) == calculate_additional_time_cost(traffic_input(), WPI)
    assert set(t) == {"inputs", "vot_by_vehicle", "final_vot_per_day"}
    assert all(t[k]["_notes"] for k in t)


def test_report_inputs_rows(case):
    (lane, minutes), tables = case
    rows = {r["Key"]: r["Value"] for r in tables["inputs"]["rows"]}
    assert rows == {"alternate_road_lane_type": lane, "additional_travel_time_min": minutes,
                    "additional_hours": round(minutes / 60, 6)}


def test_report_vehicle_rows(case):
    (lane, minutes), tables = case
    hours, cost = expected(lane, minutes)
    rows = tables["vot_by_vehicle"]["rows"]
    assert [r["Vehicle"] for r in rows] == VEHICLES
    for r in rows:
        v = r["Vehicle"]
        base = VOT_BY_LANE[lane][v]
        assert r == {"Vehicle": v, "ADT": ADT[v], "Occupancy": OCCUPANCY[v],
                     "Base_VOT_per_hr": round(base, 4), "WPI_Factor": VOT_WPI[v],
                     "Adj_VOT_per_hr": round(base * VOT_WPI[v], 4), "Add_Hours": round(hours, 6),
                     "Daily_VOT_Cost": round(cost[v], 2)}


def test_report_final_row(case):
    (lane, minutes), tables = case
    hours, cost = expected(lane, minutes)
    (row,) = tables["final_vot_per_day"]["rows"]
    assert row == {"Total_ADT": sum(ADT.values()), "Additional_Hours": round(hours, 6),
                   "Total_VOT_Rs_per_day": round(sum(cost.values()), 2)}


def test_write_report(tables, tmp_path):
    path = tmp_path / "out" / "vot_calc_report.json"
    write_report(tables, str(path))
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["report_title"] == "Value of Time (VOT) Calculation Report"
    assert data["tables"] == json.loads(json.dumps(tables))


def test_tables_match_template_layout(tables):
    with open(TEMPLATE, encoding="utf-8") as f:
        template = json.load(f)["tables"]
    assert list(tables) == list(template)
    for name, t in template.items():
        assert tables[name]["_notes"] == t["_notes"]
        assert list(tables[name]["rows"][0]) == list(t["rows"][0])
    assert [r["Key"] for r in tables["inputs"]["rows"]] == [r["Key"] for r in template["inputs"]["rows"]]


# ---------------------------------------------------------------------------
# 3. Through the road user cost
# ---------------------------------------------------------------------------
@pytest.fixture
def example():
    from examples.from_dict.Input import Input
    from examples.from_dict.wpi import wpi
    return copy.deepcopy(Input["traffic_and_road_data"]), wpi


def test_road_user_cost_writes_vot_report(example, tmp_path, monkeypatch):
    ti, wpi = example
    monkeypatch.chdir(tmp_path)
    res = calculate_road_user_costs(copy.deepcopy(ti), wpi, report=True)
    data = json.loads((tmp_path / "report" / "vot_calc_report.json").read_text(encoding="utf-8"))
    (row,) = data["tables"]["final_vot_per_day"]["rows"]
    vot = res["value_of_time"]
    assert vot == calculate_additional_time_cost(copy.deepcopy(ti), wpi)
    assert row["Total_VOT_Rs_per_day"] == round(vot["total_Cost"], 2)
    assert row["Total_ADT"] == sum(v["vehicles_per_day"] for v in ti["vehicle_data"].values())
    assert row["Additional_Hours"] == round(0.525 / 60, 6)


def test_road_user_cost_no_report_writes_nothing(example, tmp_path, monkeypatch):
    ti, wpi = example
    monkeypatch.chdir(tmp_path)
    calculate_road_user_costs(ti, wpi, report=False)
    assert os.listdir(tmp_path) == []


def test_road_user_cost_zero_adt_gives_zero_vot(example):
    ti, wpi = example
    for v in ti["vehicle_data"].values():
        v["vehicles_per_day"] = 0
    assert calculate_road_user_costs(ti, wpi, report=False)["value_of_time"]["total_Cost"] == 0
