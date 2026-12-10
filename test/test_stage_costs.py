"""Integrity tests for stage cost v2 step 2: each output key = value of one event x SPWF.

Hand case = the schedule hand case (test_schedule.py) with inflation = discount = 0, so r = 1 and
SPWF = number of events kept:
    initial 1, demolition 2, reconstruction 2, final demolition 1,
    routine inspection 5, periodic maintenance 7 (10 and 22 sit on the open end of a repair), major inspection 2, major repair 4, bearings 2, joints 0.
Closure days: construction, demolition and the 12-month repair 365.2425; bearings and joints 1.
Prices: social cost of carbon 2000 / t = 2 per kg; daily road user cost 5; daily emissions 4 kg.
Loan per construction = 1000 x 10% x 1 year x 0.5 = 50.
"""

import copy
import json
from pathlib import Path

import pytest

from three_ps_lcca_core.core.stage_cost_v2.costs import stage_costs, activity_costs
from three_ps_lcca_core.core.stage_cost_v2.cost_report import report_data

D = 365.2425  # closure days of construction, demolition and the 12-month repair


def params(ap=30, sl=10):
    return {
        "general": {"analysis_period_years": ap, "service_life_years": sl, "construction_period_months": 12,
                    "inflation_rate_percent": 0.0, "discount_rate_percent": 0.0,
                    "social_cost_of_carbon_per_tco2e": 2000, "interest_rate_percent": 10,
                    "investment_ratio": 0.5},
        "stage_costs": {
            "routine": {"inspection": {"interval_in_years": 3, "cost_per_inspection": 10},
                        "maintenance": {"interval_in_years": 3, "cost_per_maintenance": 30,
                                        "kgCO2e_per_maintenance": 3}},
            "major": {"inspection": {"interval_in_years": 6, "cost_per_inspection": 50},
                      "repair": {"interval_in_years": 4, "duration_in_months": 12, "cost_per_repair": 400,
                                 "kgCO2e_per_repair": 40}},
            "replacement_of_bearings": {"interval_in_years": 5, "duration_in_days": 1, "cost_per_replacement": 60},
            "replacement_of_expansion_joints": {"interval_in_years": 20, "duration_in_days": 1,
                                                "cost_per_replacement": 70},
        },
        "end_of_life_stage_costs": {"demolition_and_disposal": {
            "duration_in_months": 12, "cost_per_demolition": 200, "kgCO2e_per_demolition": 20}},
    }


COSTS = {
    "initial_construction": {"cost": 1000, "emissions_in_kgCO2e": 100},
    "total_scrap_value_after_demolition": 500,
    "daily_road_user_cost_with_vehicular_emissions": {
        "total_daily_ruc": 5, "total_carbon_emission": {"total_emission_kgCO2e": 4}},
}

EXPECTED = {
    "initial_stage": {
        "economic": {"initial_construction_cost": 1000, "time_cost_of_loan": 50},
        "environmental": {"initial_material_carbon_emission_cost": 100 * 2,
                          "initial_vehicular_emission_cost": 4 * D * 2},
        "social": {"initial_road_user_cost": 5 * D},
    },
    "use_stage": {
        "economic": {"routine_inspection_costs": 10 * 5, "periodic_maintenance": 30 * 7,
                     "major_inspection_costs": 50 * 2, "major_repair_cost": 400 * 4,
                     "replacement_costs_for_bearings": 60 * 2, "replacement_costs_for_expansion_joints": 0},
        "environmental": {"periodic_carbon_costs": 3 * 2 * 7,
                          "major_repair_material_carbon_emission_costs": 40 * 2 * 4,
                          "major_repair_vehicular_emission_costs": 4 * D * 2 * 4,
                          "vehicular_emission_costs_for_replacement_of_bearings": 4 * 1 * 2 * 2,
                          "vehicular_emission_costs_for_replacement_of_expansion_joints": 0},
        "social": {"major_repair_road_user_costs": 5 * D * 4,
                   "road_user_costs_for_replacement_of_bearings": 5 * 1 * 2,
                   "road_user_costs_for_replacement_of_expansion_joints": 0},
    },
    "reconstruction": {
        "economic": {"total_demolition_and_disposal_costs": 200 * 2,
                     "cost_of_reconstruction_after_demolition": 1000 * 2,
                     "total_scrap_value": 500 * 2, "time_cost_of_loan": 50 * 2},
        "environmental": {"carbon_costs_demolition_and_disposal": 20 * 2 * 2,
                          "carbon_cost_of_reconstruction_after_demolition": 100 * 2 * 2,
                          "demolition_vehicular_emission_cost": 4 * D * 2 * 2,
                          "reconstruction_vehicular_emission_cost": 4 * D * 2 * 2},
        "social": {"ruc_demolition": 5 * D * 2, "ruc_reconstruction": 5 * D * 2},
    },
    "end_of_life": {
        "economic": {"total_demolition_and_disposal_costs": 200, "total_scrap_value": 500},
        "environmental": {"carbon_costs_demolition_and_disposal": 20 * 2,
                          "demolition_vehicular_emission_cost": 4 * D * 2},
        "social": {"ruc_demolition": 5 * D},
    },
}


def test_hand_case():
    out = stage_costs(params(), COSTS)
    for s, pillars in EXPECTED.items():
        for p, keys in pillars.items():
            for k, v in keys.items():
                assert out[s][p][k] == pytest.approx(v, rel=1e-12), (s, p, k)


def test_layout_matches_expected():
    out = stage_costs(params(), COSTS)
    assert {s: {p: list(k) for p, k in v.items()} for s, v in out.items()} ==            {s: {p: list(k) for p, k in v.items()} for s, v in EXPECTED.items()}


def test_activity_costs():
    # cost 400, 40 kg, 3 closure days, SPWF 0.5, 2 per kg, daily RUC 5, daily emissions 4 kg
    assert activity_costs(400, 40, 3, 0.5, 2, 5, 4) == {
        "cost": 200, "carbon_cost": 40, "road_user_cost": 7.5, "vehicular_emission_cost": 12}


def test_no_reconstruction_gives_note():
    # analysis period 11 = construction 1 + service life 10: no rebuild before the final demolition
    out = stage_costs(params(ap=11), COSTS)
    assert list(out["reconstruction"]) == ["Note"]


# ---------------------------------------------------------------------------
# Through the full analysis on the example
# ---------------------------------------------------------------------------
def test_full_analysis_returns_stage_costs_and_cash_flow():
    from fixed_inputs.Input import Input
    from fixed_inputs.wpi import wpi
    from three_ps_lcca_core.core.main import run_full_lcc_analysis
    from three_ps_lcca_core.core.road_user_cost.main import calculate_road_user_costs
    from three_ps_lcca_core.core.stage_cost_v2.schedule import resolve_schedule

    d = copy.deepcopy(Input)
    res = run_full_lcc_analysis(copy.deepcopy(d), wpi, report=False)
    sp = dict(d["maintenance_and_stage_parameters"], general=d["general_parameters"])
    cc = dict(d["construction_costs"], daily_road_user_cost_with_vehicular_emissions=calculate_road_user_costs(
        d["traffic_and_road_data"], wpi))
    resolved = resolve_schedule(sp)
    v2 = stage_costs(sp, cc, resolved)
    assert {s: res[s] for s in v2} == v2

    # Example has 0-month construction and demolition: no closure, so no road user cost there
    assert res["initial_stage"]["social"]["initial_road_user_cost"] == 0
    assert res["reconstruction"]["social"]["ruc_reconstruction"] == 0
    assert res["end_of_life"]["economic"]["total_scrap_value"] == 0
    # The repair at 60 (v1 gave 4919018.98 at 61.5, i.e. x r ** -1.5).
    # Was 5028184.58 with a rounded daily road user cost and two-wheeler damage cost 11651 (now 10194, IRC SP 30 Table 9)
    assert res["use_stage"]["social"]["major_repair_road_user_costs"] == pytest.approx(5028156.49, abs=0.01)

    # Cash flow: only the years kept, cost per event at base-year prices
    cf = res["cash_flow"]
    ri = resolved["activities"]["routine_inspection"]
    cost = d["maintenance_and_stage_parameters"]["stage_costs"]["routine"]["inspection"]["cost_per_inspection"]
    assert sorted(y for y, e in cf["years"].items() if "routine_inspection" in e["activities"]) == ri["years"]
    for y in ri["dropped_years"]:
        assert "routine_inspection" not in cf["years"].get(y, {"activities": []})["activities"]
    assert cf["all_components"]["routine_inspection"] == {"routine_inspection_costs": pytest.approx(cost)}


# ---------------------------------------------------------------------------
# Report tables
# ---------------------------------------------------------------------------
TEMPLATE = Path(__file__).resolve().parents[1] / "report" / "template" / "stage_cost_report.json"

# Hand case per event (cost, kgCO2e), closure days and SPWF (= events kept, r = 1)
PER_EVENT = {
    "initial_construction": (1000, 100, D, 1), "demolition": (200, 20, D, 2),
    "reconstruction": (1000, 100, D, 2), "final_demolition": (200, 20, D, 1),
    "routine_inspection": (10, 0, None, 5), "periodic_maintenance": (30, 3, None, 7),
    "major_inspection": (50, 0, None, 2), "major_repair": (400, 40, D, 4),
    "bearing_replacement": (60, 0, 1, 2), "expansion_joint_replacement": (70, 0, 1, 0),
}


@pytest.fixture
def tables():
    t = {}
    stage_costs(params(), COSTS, tables=t)
    return t


def test_tables_do_not_change_result(tables):
    assert stage_costs(params(), COSTS, tables={}) == stage_costs(params(), COSTS)
    assert list(tables) == ["inputs", "activities", "loan_and_scrap", "stages"]
    assert all(tables[k]["_notes"] for k in tables)


def test_report_inputs_rows(tables):
    rows = {r["Key"]: r["Value"] for r in tables["inputs"]["rows"]}
    assert rows == {"social_cost_of_carbon_per_tco2e": 2000, "carbon_cost_per_kg": 2, "total_daily_ruc": 5,
                    "total_emission_kgCO2e": 4, "interest_rate_percent": 10, "investment_ratio": 0.5,
                    "time_cost_of_loan": 50, "total_scrap_value_after_demolition": 500}


def test_report_activity_rows(tables):
    rows = tables["activities"]["rows"]
    assert [r["Activity"] for r in rows] == list(PER_EVENT)
    for r in rows:
        cost, kg, shown_days, spwf = PER_EVENT[r["Activity"]]
        days = shown_days or 0  # no duration (None) closes nothing
        assert r == {"Activity": r["Activity"], "Cost_per_Event": cost, "kgCO2e_per_Event": kg,
                     "Closure_Days": None if shown_days is None else round(days, 4), "SPWF": spwf, "Cost": cost * spwf,
                     "Carbon_Cost": kg * 2 * spwf, "Road_User_Cost": round(5 * days * spwf, 2),
                     "Vehicular_Emission_Cost": round(4 * days * 2 * spwf, 2)}


def test_report_loan_and_scrap_rows(tables):
    assert [(r["Stage"], r["Item"], r["Per_Event"], r["SPWF"], r["Present_Value"])
            for r in tables["loan_and_scrap"]["rows"]] == [
        ("initial_stage", "time_cost_of_loan", 50, 1, 50), ("reconstruction", "time_cost_of_loan", 50, 2, 100),
        ("reconstruction", "total_scrap_value", 500, 2, 1000), ("end_of_life", "total_scrap_value", 500, 1, 500)]


def test_report_stage_rows(tables):
    rows = {r["Stage"]: r for r in tables["stages"]["rows"]}
    assert list(rows) == list(EXPECTED)
    for stage, pillars in EXPECTED.items():
        sums = {p: sum(pillars[p].values()) for p in pillars}
        # the scrap value is a credit: the stage total subtracts it
        sums["economic"] -= 2 * pillars["economic"].get("total_scrap_value", 0)
        assert rows[stage] == {"Stage": stage, "Economic": round(sums["economic"], 2),
                               "Environmental": round(sums["environmental"], 2),
                               "Social": round(sums["social"], 2), "Total": round(sum(sums.values()), 2)}


def test_report_stage_row_for_no_reconstruction():
    t = {}
    stage_costs(params(ap=11), COSTS, tables=t)
    (row,) = [r for r in t["stages"]["rows"] if r["Stage"] == "reconstruction"]
    assert row == {"Stage": "reconstruction", "Economic": 0, "Environmental": 0, "Social": 0, "Total": 0}


def test_report_data(tables):
    data = report_data(tables)
    assert data["report_title"] == "Stage Cost Report"
    assert data["tables"] == json.loads(json.dumps(tables))


def test_template_is_the_hand_case(tables):
    with open(TEMPLATE, encoding="utf-8") as f:
        assert json.load(f)["tables"] == json.loads(json.dumps(tables))


def test_full_analysis_returns_report():
    from fixed_inputs.Input import Input
    from fixed_inputs.wpi import wpi
    from three_ps_lcca_core.core.main import run_full_lcc_analysis

    data = run_full_lcc_analysis(copy.deepcopy(Input), wpi, report=True)["report"]["stage_cost_report"]
    rows = {r["Activity"]: r for r in data["tables"]["activities"]["rows"]}
    assert rows["routine_inspection"]["Cost"] == 623929.93  # 28 inspections dropped by clashes
    assert rows["initial_construction"]["Road_User_Cost"] == 0  # 0-month construction closes nothing


def test_debug_writes_every_report_page(tmp_path, monkeypatch):
    from fixed_inputs.Input import Input
    from fixed_inputs.wpi import wpi
    from three_ps_lcca_core.core.main import run_full_lcc_analysis

    monkeypatch.chdir(tmp_path)
    res = run_full_lcc_analysis(copy.deepcopy(Input), wpi, debug=True, report=False)  # debug implies report
    names = ["accident_calc_report", "voc_calc_report", "vot_calc_report", "carbon_calc_report",
             "schedule_report", "stage_cost_report"]
    assert list(res["report"]) == names
    for name in names:
        page = json.loads((tmp_path / "report" / f"{name}.json").read_text(encoding="utf-8"))
        assert page == json.loads(json.dumps(res["report"][name]))
