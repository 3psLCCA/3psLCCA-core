"""Integrity tests for the vehicle carbon emission calculation and its report tables.

Expected values are worked out here, never by calling the code under test.

    Daily emission (kgCO2e/day) = sum over vehicles: ADT x kgCO2e_per_km x additional reroute distance (km)
    Vehicles without a numeric ADT or emission factor are left out.
"""

import copy
import json
import os
from pathlib import Path

import pytest

from three_ps_lcca_core.core.road_user_cost.total_carbon_emission.core import calculate_total_carbon_emission
from three_ps_lcca_core.core.road_user_cost.total_carbon_emission.report import write_report
from three_ps_lcca_core.core.road_user_cost.main import calculate_road_user_costs

TEMPLATE = Path(__file__).resolve().parents[1] / "report" / "template" / "carbon_calc_report.json"

VEHICLES = ["small_cars", "big_cars", "two_wheelers", "ordinary_buses", "deluxe_buses", "lcv", "mcv", "hcv"]
# Distinct factors and ADTs per vehicle so a wrong lookup changes the answer.
FACTOR = {v: round(0.05 + 0.1 * i, 2) for i, v in enumerate(VEHICLES)}
ADT = {v: 100 * (i + 1) for i, v in enumerate(VEHICLES)}


def vehicle_data(adt=ADT, factor=FACTOR):
    return {v: {"vehicles_per_day": adt[v], "kgCO2e_per_km": factor[v]} for v in adt}


def expected(distance, adt=ADT, factor=FACTOR):
    return {v: adt[v] * factor[v] * distance for v in adt}


# ---------------------------------------------------------------------------
# 1. Result
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("distance", [2.5, 0.175, 0.0])
def test_result_matches_hand_computation(distance):
    out = calculate_total_carbon_emission(vehicle_data(), distance)
    assert out["unit"] == "kgCO2e/day"
    assert out["distance_per_day_km"] == distance
    assert out["total_emission_kgCO2e"] == pytest.approx(sum(expected(distance).values()), rel=1e-12)


def test_literal_example():
    # 2.5 km: sum(ADT x factor) = 100*.05 + 200*.15 + 300*.25 + 400*.35 + 500*.45 + 600*.55 + 700*.65 + 800*.75
    #       = 5 + 30 + 75 + 140 + 225 + 330 + 455 + 600 = 1860 kgCO2e/km -> x 2.5 = 4650
    assert calculate_total_carbon_emission(vehicle_data(), 2.5)["total_emission_kgCO2e"] == pytest.approx(4650)


@pytest.mark.parametrize("bad", [None, "abc"])
@pytest.mark.parametrize("field", ["vehicles_per_day", "kgCO2e_per_km"])
def test_vehicle_without_numeric_data_is_left_out(field, bad):
    vd = vehicle_data()
    vd["hcv"][field] = bad
    t = {}
    out = calculate_total_carbon_emission(vd, 2.5, t)
    kept = {v: e for v, e in expected(2.5).items() if v != "hcv"}
    assert out["total_emission_kgCO2e"] == pytest.approx(sum(kept.values()))
    assert [r["Vehicle"] for r in t["emission_by_vehicle"]["rows"]] == VEHICLES[:-1]
    assert t["final_emission_per_day"]["rows"][0]["Total_ADT"] == sum(ADT[v] for v in kept)


# ---------------------------------------------------------------------------
# 2. Report tables
# ---------------------------------------------------------------------------
CASES = {"round": 2.5, "example": 0.175, "zero": 0.0}


@pytest.fixture(params=list(CASES))
def case(request):
    distance = CASES[request.param]
    t = {}
    calculate_total_carbon_emission(vehicle_data(), distance, t)
    return distance, t


@pytest.fixture
def tables(case):
    return case[1]


def test_tables_do_not_change_result():
    t = {}
    assert calculate_total_carbon_emission(vehicle_data(), 2.5, t) == calculate_total_carbon_emission(vehicle_data(), 2.5)
    assert set(t) == {"inputs", "emission_by_vehicle", "final_emission_per_day"}
    assert all(t[k]["_notes"] for k in t)


def test_report_inputs_rows(case):
    distance, tables = case
    assert tables["inputs"]["rows"] == [{"Param": "Additional Reroute Distance", "Key": "additional_reroute_distance_km",
                                         "Value": distance, "Unit": "km"}]


def test_report_vehicle_rows(case):
    distance, tables = case
    e = expected(distance)
    rows = tables["emission_by_vehicle"]["rows"]
    assert [r["Vehicle"] for r in rows] == VEHICLES
    for r in rows:
        v = r["Vehicle"]
        assert r == {"Vehicle": v, "ADT": ADT[v], "Emission_Factor_kgCO2e_per_km": FACTOR[v],
                     "Distance_km": distance, "Daily_Emission_kgCO2e": round(e[v], 4)}


def test_report_final_row(case):
    distance, tables = case
    (row,) = tables["final_emission_per_day"]["rows"]
    assert row == {"Total_ADT": sum(ADT.values()), "Distance_km": distance,
                   "Total_Emission_kgCO2e_per_day": round(sum(expected(distance).values()), 4)}


def test_write_report(tables, tmp_path):
    path = tmp_path / "out" / "carbon_calc_report.json"
    write_report(tables, str(path))
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["report_title"] == "Vehicle Carbon Emission Calculation Report"
    assert data["tables"] == json.loads(json.dumps(tables))


def test_tables_match_template_layout(tables):
    with open(TEMPLATE, encoding="utf-8") as f:
        template = json.load(f)
    assert template["report_title"] == "Vehicle Carbon Emission Calculation Report"
    template = template["tables"]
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


def test_road_user_cost_writes_carbon_report(example, tmp_path, monkeypatch):
    ti, wpi = example
    monkeypatch.chdir(tmp_path)
    res = calculate_road_user_costs(copy.deepcopy(ti), wpi, report=True)
    data = json.loads((tmp_path / "report" / "carbon_calc_report.json").read_text(encoding="utf-8"))
    (row,) = data["tables"]["final_emission_per_day"]["rows"]
    tce = res["total_carbon_emission"]
    distance = ti["road_and_detour"]["additional_reroute_distance_km"]
    hand = sum(v["vehicles_per_day"] * v["kgCO2e_per_km"] for v in ti["vehicle_data"].values()) * distance
    assert tce["total_emission_kgCO2e"] == pytest.approx(hand, rel=1e-12)
    assert row["Total_Emission_kgCO2e_per_day"] == round(tce["total_emission_kgCO2e"], 4)
    assert row["Total_ADT"] == sum(v["vehicles_per_day"] for v in ti["vehicle_data"].values())
    assert row["Distance_km"] == distance
    assert sorted(os.listdir(tmp_path / "report")) == ["accident_calc_report.json", "carbon_calc_report.json",
                                                       "voc_calc_report.json", "vot_calc_report.json"]


def test_road_user_cost_no_report_writes_nothing(example, tmp_path, monkeypatch):
    ti, wpi = example
    monkeypatch.chdir(tmp_path)
    calculate_road_user_costs(ti, wpi, report=False)
    assert os.listdir(tmp_path) == []


def test_road_user_cost_zero_adt_gives_zero_emission(example):
    ti, wpi = example
    for v in ti["vehicle_data"].values():
        v["vehicles_per_day"] = 0
    tce = calculate_road_user_costs(ti, wpi, report=False)["total_carbon_emission"]
    assert tce["total_emission_kgCO2e"] == 0
    assert tce["distance_per_day_km"] == ti["road_and_detour"]["additional_reroute_distance_km"]
