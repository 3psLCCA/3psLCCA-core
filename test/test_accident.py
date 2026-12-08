"""Integrity tests for the accident cost calculation and its report tables.

Expected values are worked out here from IRC SP 30:2019 Tables 8 & 9 (restated below),
never by calling the code under test.

    Total daily accidents = crash rate x work zone multiplier x reroute distance / 1e6
    Human cost   = sum over severities: accidents x severity% / 100 x Table 8 cost x WPI[severity]
    Damage cost  = sum over vehicles:   accidents x share% / 100 x Table 9 cost x WPI[vehicle].property_damage
    Deluxe buses use the ordinary bus damage cost and WPI.
"""

import copy
import json
import os
from pathlib import Path

import pytest

from three_ps_lcca_core.core.road_user_cost.accident_cost.core import accident_cost
from three_ps_lcca_core.core.road_user_cost.accident_cost.report import report_data
from three_ps_lcca_core.core.road_user_cost.main import calculate_road_user_costs

TEMPLATE = Path(__file__).resolve().parents[1] / "report" / "template" / "accident_calc_report.json"

# IRC SP 30:2019 Table 8 (INR per accident) and Table 9 (INR vehicle damage per accident)
TABLE8 = {"fatal": 1325049, "major": 432651, "minor": 46680}
TABLE9 = {"small_cars": 40088, "big_cars": 40088, "two_wheelers": 10194, "ordinary_buses": 116585,
          "lcv": 120494, "hcv": 120494, "mcv": 205483}

VEHICLES = ["small_cars", "big_cars", "two_wheelers", "ordinary_buses", "deluxe_buses", "lcv", "mcv", "hcv"]

# Distinct factors per vehicle so a wrong lookup changes the answer.
DAMAGE_WPI = {"small_cars": 1.10, "big_cars": 1.20, "two_wheelers": 1.30, "ordinary_buses": 1.40,
              "deluxe_buses": 9.99, "lcv": 1.50, "mcv": 1.60, "hcv": 1.70}
# Severity WPI is read from the first WPI entry (the one the input validator checks);
# the other entries get different values so reading any other entry changes the answer.
SEVERITY_WPI = {"fatal": 1.05, "major": 1.15, "minor": 1.25}
WPI = {"year": 2024, "WPI": {
    v: {"property_damage": DAMAGE_WPI[v],
        **{k: x if i == 0 else 2 * x for k, x in SEVERITY_WPI.items()}}
    for i, v in enumerate(VEHICLES)}}

SHARES = {"small_cars": 20.0, "big_cars": 10.0, "two_wheelers": 40.0, "ordinary_buses": 5.0,
          "deluxe_buses": 5.0, "lcv": 8.0, "mcv": 2.0, "hcv": 10.0}
SEVERITY = {"minor_percent": 30.0, "major_percent": 50.0, "fatal_percent": 20.0}


def traffic_input(crash_rate=2000.0, wz=1.5, dist=2.0, shares=SHARES, severity=SEVERITY):
    return {
        "vehicle_data": {v: {"vehicles_per_day": 100 * (i + 1), **({"accident_share_percent": shares[v]} if v in shares else {})}
                         for i, v in enumerate(VEHICLES)},
        "accident_severity_distribution": dict(severity),
        "road_and_detour": {"additional_reroute_distance_km": dist,
                            "crash_rate_accidents_per_million_road_km_per_day": crash_rate,
                            "work_zone_multiplier": wz},
    }


def expected(crash_rate=2000.0, wz=1.5, dist=2.0, shares=SHARES, severity=SEVERITY):
    acc = crash_rate * wz * dist / 1e6
    human = {s.removesuffix("_percent"): acc * p / 100 * TABLE8[s.removesuffix("_percent")] * SEVERITY_WPI[s.removesuffix("_percent")]
             for s, p in severity.items()}
    damage = {}
    for v in VEHICLES:
        look = "ordinary_buses" if v == "deluxe_buses" else v
        damage[v] = acc * shares.get(v, 0) / 100 * TABLE9[look] * DAMAGE_WPI[look]
    return acc, human, damage


# ---------------------------------------------------------------------------
# 1. Result
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("crash_rate,wz,dist", [(2000.0, 1.5, 2.0), (3385.23, 1.0, 0.175), (500.0, 2.0, 10.0)])
def test_result_matches_hand_computation(crash_rate, wz, dist):
    out = accident_cost(traffic_input(crash_rate, wz, dist), WPI)
    acc, human, damage = expected(crash_rate, wz, dist)
    # Not rounded: the report rounds for display, the result keeps full precision
    assert out["calculated_total_daily_accidents"] == pytest.approx(acc, rel=1e-12)
    assert out["human_cost_INR_per_day"] == pytest.approx(sum(human.values()), rel=1e-12)
    assert out["vehicle_damage_cost_INR_per_day"] == pytest.approx(sum(damage.values()), rel=1e-12)
    assert out["total_accident_cost_INR_per_day"] == pytest.approx(
        sum(human.values()) + sum(damage.values()), rel=1e-12)
    for s, p in SEVERITY.items():
        assert out["accident_severity_distribution_counts"][s.removesuffix("_percent")] == pytest.approx(
            acc * p / 100, rel=1e-12)


def test_literal_example():
    # 2000 x 1.5 x 2 / 1e6 = 0.006 accidents/day
    # human: 0.0018*46680*1.25 + 0.003*432651*1.15 + 0.0012*1325049*1.05 = 105.03 + 1492.64595 + 1669.56174
    # damage: 0.006 x (0.20*40088*1.1 + 0.10*40088*1.2 + 0.40*10194*1.3 + 0.10*116585*1.4
    #                  + 0.08*120494*1.5 + 0.02*205483*1.6 + 0.10*120494*1.7) = 460.628496
    # (ordinary + deluxe buses = 10%, both at the ordinary bus cost and WPI)
    out = accident_cost(traffic_input(), WPI)
    assert out["calculated_total_daily_accidents"] == pytest.approx(0.006)
    assert out["human_cost_INR_per_day"] == pytest.approx(3267.23769)
    assert out["vehicle_damage_cost_INR_per_day"] == pytest.approx(460.628496)
    assert out["total_accident_cost_INR_per_day"] == pytest.approx(3727.866186)


def test_deluxe_buses_use_ordinary_bus_cost_and_wpi():
    shares = {"deluxe_buses": 100.0}
    out = accident_cost(traffic_input(shares=shares), WPI)
    assert out["vehicle_damage_cost_INR_per_day"] == pytest.approx(0.006 * 116585 * 1.40)


def test_missing_share_counts_as_zero():
    shares = {"hcv": 100.0}  # every other vehicle has no accident_share_percent key
    out = accident_cost(traffic_input(shares=shares), WPI)
    assert out["vehicle_damage_cost_INR_per_day"] == pytest.approx(0.006 * 120494 * 1.70)


def test_zero_crash_rate_gives_zero():
    out = accident_cost(traffic_input(crash_rate=0.0), WPI)
    assert out["total_accident_cost_INR_per_day"] == 0
    assert out["calculated_total_daily_accidents"] == 0


# ---------------------------------------------------------------------------
# 2. Report tables
# ---------------------------------------------------------------------------
# (crash rate, work zone multiplier, distance): a round case and the example's values,
# whose counts need all 8 decimals (0.00059242 accidents/day)
CASES = {"round": (2000.0, 1.5, 2.0), "example": (3385.23, 1.0, 0.175)}


@pytest.fixture(params=list(CASES))
def case(request):
    args = CASES[request.param]
    t = {}
    accident_cost(traffic_input(*args), WPI, t)
    return args, t


@pytest.fixture
def tables(case):
    return case[1]


def test_tables_do_not_change_result():
    t = {}
    assert accident_cost(traffic_input(), WPI, t) == accident_cost(traffic_input(), WPI)
    assert set(t) == {"inputs", "human_cost_by_severity", "vehicle_damage_by_vehicle",
                      "final_accident_cost_per_day"}
    assert all(t[k]["_notes"] for k in t)


def test_report_inputs_rows(case):
    (crash, wz, dist), tables = case
    rows = {r["Key"]: r["Value"] for r in tables["inputs"]["rows"]}
    assert rows == {"additional_reroute_distance_km": dist,
                    "crash_rate_accidents_per_million_road_km_per_day": crash,
                    "work_zone_multiplier": wz,
                    "calculated_total_daily_accidents": round(crash * wz * dist / 1e6, 8)}


def test_report_human_rows(case):
    args, tables = case
    acc, human, _ = expected(*args)
    rows = tables["human_cost_by_severity"]["rows"]
    assert [r["Severity"] for r in rows] == ["minor", "major", "fatal"]
    for r in rows:
        s = r["Severity"]
        pct = SEVERITY[s + "_percent"]
        assert r["Severity_Pct"] == pct
        assert r["Accident_Count"] == round(acc * pct / 100, 8)
        assert r["Base_Cost"] == TABLE8[s]
        assert r["WPI_Factor"] == SEVERITY_WPI[s]
        assert r["Adj_Cost"] == round(TABLE8[s] * SEVERITY_WPI[s], 2)
        assert r["Total_Human_Cost"] == round(human[s], 2)


def test_report_damage_rows(case):
    args, tables = case
    acc, _, damage = expected(*args)
    rows = tables["vehicle_damage_by_vehicle"]["rows"]
    assert [r["Vehicle"] for r in rows] == VEHICLES
    for i, r in enumerate(rows):
        v = r["Vehicle"]
        look = "ordinary_buses" if v == "deluxe_buses" else v
        assert r["ADT"] == 100 * (i + 1)
        assert r["Accident_Share_Pct"] == SHARES[v]
        assert r["Accident_Count"] == round(acc * SHARES[v] / 100, 8)
        assert r["Base_Damage_Cost"] == TABLE9[look]
        assert r["WPI_Factor"] == DAMAGE_WPI[look]
        assert r["Adj_Damage_Cost"] == round(TABLE9[look] * DAMAGE_WPI[look], 2)
        assert r["Total_Damage_Cost"] == round(damage[v], 2)


def test_report_final_row(case):
    args, tables = case
    acc, human, damage = expected(*args)
    (row,) = tables["final_accident_cost_per_day"]["rows"]
    assert row == {"Total_Daily_Accidents": round(acc, 8),
                   "Human_Cost_INR_per_day": round(sum(human.values()), 2),
                   "Vehicle_Damage_Cost_INR_per_day": round(sum(damage.values()), 2),
                   "Total_Accident_Cost_INR_per_day": round(sum(human.values()) + sum(damage.values()), 2)}


def test_report_data(tables):
    data = report_data(tables)
    assert data["report_title"] == "Accident Cost Calculation Report"
    assert data["tables"] == json.loads(json.dumps(tables))


def test_tables_match_template_layout(tables):
    with open(TEMPLATE, encoding="utf-8") as f:
        template = json.load(f)["tables"]
    assert list(tables) == list(template)
    for name, t in template.items():
        assert tables[name]["_notes"] == t["_notes"]
        assert list(tables[name]["rows"][0]) == list(t["rows"][0])


def test_severity_wpi_comes_from_first_wpi_entry():
    severity = {"fatal_percent": 100.0, "major_percent": 0.0, "minor_percent": 0.0}
    out = accident_cost(traffic_input(severity=severity), WPI)
    assert out["human_cost_INR_per_day"] == pytest.approx(0.006 * 1325049 * 1.05)


# ---------------------------------------------------------------------------
# 3. Through the road user cost
# ---------------------------------------------------------------------------
@pytest.fixture
def example():
    from fixed_inputs.Input import Input
    from fixed_inputs.wpi import wpi
    return copy.deepcopy(Input["traffic_and_road_data"]), wpi


def test_road_user_cost_returns_accident_report(example):
    ti, wpi = example
    reports = {}
    res = calculate_road_user_costs(copy.deepcopy(ti), wpi, reports)
    data = reports["accident_calc_report"]
    (row,) = data["tables"]["final_accident_cost_per_day"]["rows"]
    ac = res["accident_cost"]
    assert ac == accident_cost(copy.deepcopy(ti), wpi)
    # The report rounds to 2 decimals; the result is not rounded
    assert row["Total_Accident_Cost_INR_per_day"] == round(ac["total_accident_cost_INR_per_day"], 2)
    assert row["Human_Cost_INR_per_day"] == round(ac["human_cost_INR_per_day"], 2)
    assert row["Vehicle_Damage_Cost_INR_per_day"] == round(ac["vehicle_damage_cost_INR_per_day"], 2)
    # example: 3385.23 x 1.0 x 0.175 / 1e6
    assert ac["calculated_total_daily_accidents"] == pytest.approx(3385.23 * 0.175 / 1e6, rel=1e-12)


def test_road_user_cost_writes_no_files(example, tmp_path, monkeypatch):
    ti, wpi = example
    monkeypatch.chdir(tmp_path)
    calculate_road_user_costs(ti, wpi)
    assert os.listdir(tmp_path) == []


def test_road_user_cost_zero_adt_gives_zero_accident_cost(example):
    ti, wpi = example
    for v in ti["vehicle_data"].values():
        v["vehicles_per_day"] = 0
    ac = calculate_road_user_costs(ti, wpi)["accident_cost"]
    assert ac["total_accident_cost_INR_per_day"] == 0
    assert ac["human_cost_INR_per_day"] == 0
    assert ac["vehicle_damage_cost_INR_per_day"] == 0
    assert ac["calculated_total_daily_accidents"] == 0
