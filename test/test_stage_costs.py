"""Integrity tests for stage_cost/costs.py: each output key = value of one event x SPWF.

Hand case = the schedule hand case (test_schedule.py) with inflation = discount = 0, so r = 1 and
SPWF = number of events kept. Clash detection on (detect_clashes=True):
    initial 1, demolition 2, reconstruction 2, final demolition 1,
    routine inspection 5, periodic maintenance 7 (10 and 22 sit on the open end of a repair), major inspection 2, major repair 4, bearings 2, joints 0.
Closure days: construction, demolition and the 12-month repair 365.2425; bearings and joints 1.
Prices: social cost of carbon 2000 / t = 2 per kg; daily road user cost 5; daily emissions 4 kg.
Loan per construction = 1000 x 10% x 1 year x 0.5 = 50.
End-of-life routes per demolition (cost, kgCO2e): reuse (15, 1), scrap (500, 5), dumping (25, 3).
"""

import copy

import pytest

from three_ps_lcca_core.core.stage_cost.costs import calculate_stage_costs, event_cost
from three_ps_lcca_core.inputs.input import validate_input


def stage_costs(inputs, ruc):
    """The stage costs with clash detection on."""
    return calculate_stage_costs(inputs, ruc, detect_clashes=True)

D = 365.2425  # closure days of construction, demolition and the 12-month repair


def params(ap=30, sl=10):
    return {
        "general_parameters": {"analysis_period_years": ap, "service_life_years": sl, "construction_period_months": 12,
                    "inflation_rate_percent": 0.0, "discount_rate_percent": 0.0,
                    "social_cost_of_carbon_per_tco2e": 2000, "interest_rate_percent": 10,
                    "investment_ratio": 0.5},
        "initial_stage": {"construction": {"cost": 1000, "emissions_in_kgCO2e": 100}},
        "use_stage": {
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
        "end_of_life": {
            "demolition": {"duration_in_months": 12, "cost": 200, "emissions_in_kgCO2e": 20},
            "reuse": {"cost": 15, "emissions_in_kgCO2e": 1},
            "scrap": {"cost": 500, "emissions_in_kgCO2e": 5},
            "dumping": {"cost": 25, "emissions_in_kgCO2e": 3},
        },
    }


COSTS = {"total_daily_ruc": 5, "total_carbon_emission": {"total_emission_kgCO2e": 4}}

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
        "economic": {"demolition_cost": 200 * 2,
                     "reuse_cost": 15 * 2, "scrap_cost": 500 * 2, "dumping_cost": 25 * 2,
                     "cost_of_reconstruction_after_demolition": 1000 * 2, "time_cost_of_loan": 50 * 2},
        "environmental": {"demolition_carbon_cost": 20 * 2 * 2,
                          "reuse_carbon_cost": 1 * 2 * 2, "scrap_carbon_cost": 5 * 2 * 2,
                          "dumping_carbon_cost": 3 * 2 * 2,
                          "carbon_cost_of_reconstruction_after_demolition": 100 * 2 * 2,
                          "demolition_vehicular_emission_cost": 4 * D * 2 * 2,
                          "reconstruction_vehicular_emission_cost": 4 * D * 2 * 2},
        "social": {"ruc_demolition": 5 * D * 2, "ruc_reconstruction": 5 * D * 2},
    },
    "end_of_life": {
        "economic": {"demolition_cost": 200, "reuse_cost": 15, "scrap_cost": 500, "dumping_cost": 25},
        "environmental": {"demolition_carbon_cost": 20 * 2, "reuse_carbon_cost": 1 * 2,
                          "scrap_carbon_cost": 5 * 2, "dumping_carbon_cost": 3 * 2,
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


def test_event_cost():
    # One event: cost 400, 40 kg, 3 closure days, 2 per kg, daily RUC 5, daily emissions 4 kg
    assert event_cost(400, 40, 3, 2, 5, 4) == {
        "cost": 400, "carbon_cost": 80, "road_user_cost": 15, "vehicular_emission_cost": 24}


def test_event_cost_without_closure():
    # Inspections and maintenance do not close the bridge (None): no road user cost
    assert event_cost(10, 3, None, 2, 5, 4) == {
        "cost": 10, "carbon_cost": 6, "road_user_cost": 0, "vehicular_emission_cost": 0}


def test_clash_detection_off_by_default_keeps_every_inspection():
    # Without clash detection the routine inspections at 7 and 19 (major inspection years) stay: 7, not 5
    out = calculate_stage_costs(params(), COSTS)
    assert out["use_stage"]["economic"]["routine_inspection_costs"] == pytest.approx(10 * 7)


def test_input_not_changed():
    inputs = params()
    before = copy.deepcopy(inputs)
    stage_costs(inputs, COSTS)
    assert inputs == before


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
    from three_ps_lcca_core import run_full_lcc_analysis
    from three_ps_lcca_core.core.road_user_cost.main import calculate_road_user_costs
    from three_ps_lcca_core.core.stage_cost.schedule import schedule

    d = copy.deepcopy(Input)
    res = run_full_lcc_analysis(copy.deepcopy(d), wpi, cash_flow=True, detect_clashes=True)["result"]
    inputs = validate_input(d, wpi)["inputs"]
    ruc = calculate_road_user_costs(inputs["traffic_and_road_data"], inputs["wpi"])
    resolved = schedule(inputs, detect_clashes=True)
    expected = stage_costs(inputs, ruc)
    assert {s: res[s] for s in expected} == expected

    # Example has 0-month construction and demolition: no closure, so no road user cost there
    assert res["initial_stage"]["social"]["initial_road_user_cost"] == 0
    assert res["reconstruction"]["social"]["ruc_reconstruction"] == 0
    assert res["end_of_life"]["economic"]["scrap_cost"] == 0
    # The repair at 60 (v1 gave 4919018.98 at 61.5, i.e. x r ** -1.5).
    # Was 5028184.58 with a rounded daily road user cost and two-wheeler damage cost 11651 (now 10194, IRC SP 30 Table 9)
    assert res["use_stage"]["social"]["major_repair_road_user_costs"] == pytest.approx(5028156.49, abs=0.01)

    # Cash flow: only the years kept, cost per event at base-year prices
    cf = res["cash_flow"]
    ri = resolved["activities"]["routine_inspection"]
    cost = d["use_stage"]["routine"]["inspection"]["cost_per_inspection"]
    assert sorted(y for y, e in cf["years"].items() if "routine_inspection" in e["activities"]) == ri["years"]
    for y in ri["dropped_years"]:
        assert "routine_inspection" not in cf["years"].get(y, {"activities": []})["activities"]
    assert cf["all_components"]["routine_inspection"] == {"routine_inspection_costs": pytest.approx(cost)}
