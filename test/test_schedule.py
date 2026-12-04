"""Integrity tests for stage cost v2 step 1: the conflict-free timeline and the SPWF of each activity.

Expected years are worked out by hand below, never by calling the code under test.

Hand case (H): analysis period 30, service life 10, construction 12 months, demolition 12 months.
    Cycle = construction 1 + use 10 + demolition 1 = 12 years.
    Construction spans [0,1], [12,13], [24,25]; reconstruction demolition ends at 12 and 24
    (spans [11,12], [23,24]); the rebuild at 24 is done at 25 < final demolition start 29.
    Final demolition at 30 (span [29,30]). Use-stage events: op start + k x interval,
    k x interval < service life, year < 29 (use ends where the final demolition starts).
        routine inspection   every 3: 4 7 10 | 16 19 22 | 28
        periodic maintenance every 3: 4 7 10 | 16 19 22 | 28
        major inspection     every 6: 7 | 19
        major repair every 4, 12 months: 5 9 | 17 21   (spans [5,6] [9,10] [17,18] [21,22])
        bearings     every 5, 1 day:  6 | 18
        joints       every 20: none (20 is not < service life 10)
    Clashes:
        major repair blocks periodic maintenance: 10 and 22 sit on the end of a repair span -> dropped
        major inspection blocks routine inspection: 7 and 19 dropped
        the rebuild starting as demolition ends is a sequence, not a clash
"""

import copy

import pytest

from three_ps_lcca_core.core.stage_cost_v2.schedule import resolve_schedule, schedule


def params(ap=30, sl=10, con_months=12, dem_months=12, inflation=0.0, discount=0.0,
           ri=3, pm=3, mi=6, mr=4, mr_months=12, br=5, br_days=1, ej=20, ej_days=1):
    return {
        "general": {"analysis_period_years": ap, "service_life_years": sl,
                    "construction_period_months": con_months,
                    "inflation_rate_percent": inflation, "discount_rate_percent": discount},
        "stage_costs": {
            "routine": {"inspection": {"interval_in_years": ri}, "maintenance": {"interval_in_years": pm}},
            "major": {"inspection": {"interval_in_years": mi},
                      "repair": {"interval_in_years": mr, "duration_in_months": mr_months}},
            "replacement_of_bearings": {"interval_in_years": br, "duration_in_days": br_days},
            "replacement_of_expansion_joints": {"interval_in_years": ej, "duration_in_days": ej_days},
        },
        "end_of_life_stage_costs": {"demolition_and_disposal": {"duration_in_months": dem_months}},
    }


SCHEDULED = {
    "initial_construction": [0],
    "reconstruction_demolition": [12, 24],
    "reconstruction": [12, 24],
    "final_demolition": [30],
    "routine_inspection": [4, 7, 10, 16, 19, 22, 28],
    "periodic_maintenance": [4, 7, 10, 16, 19, 22, 28],
    "major_inspection": [7, 19],
    "major_repair": [5, 9, 17, 21],
    "bearing_replacement": [6, 18],
    "expansion_joint_replacement": [],
}
KEPT = {**SCHEDULED,
        "routine_inspection": [4, 10, 16, 22, 28],
        "periodic_maintenance": [4, 7, 16, 19, 28]}
DROPPED = {a: [y for y in SCHEDULED[a] if y not in KEPT[a]] for a in SCHEDULED}
# Days the bridge is closed per event: months x 365.2425 / 12, bearings and joints in days.
# Construction, demolition and the 12-month repair are each 365.2425 days; inspections and maintenance 0.
CLOSURE_DAYS = {"initial_construction": 365.2425, "reconstruction_demolition": 365.2425,
                "reconstruction": 365.2425, "final_demolition": 365.2425,
                "routine_inspection": 0, "periodic_maintenance": 0, "major_inspection": 0,
                "major_repair": 365.2425, "bearing_replacement": 1, "expansion_joint_replacement": 1}


# ---------------------------------------------------------------------------
# 1. Schedule and clashes
# ---------------------------------------------------------------------------
def test_schedule_before_clashes():
    assert schedule(params()) == SCHEDULED


def test_kept_and_dropped_years():
    out = resolve_schedule(params())["activities"]
    assert list(out) == list(SCHEDULED)
    for a in SCHEDULED:
        assert out[a]["years"] == KEPT[a], a
        assert out[a]["dropped_years"] == DROPPED[a], a


def test_repair_overlapping_demolition_is_dropped():
    # Every 8 years for 3 years: 9 [9,12] and 21 [21,24] run into the demolitions [11,12], [23,24]
    out = resolve_schedule(params(mr=8, mr_months=36))["activities"]["major_repair"]
    assert out["years"] == [] and out["dropped_years"] == [9, 21]
    assert out["spwf"] == 0


def test_closure_days():
    acts = resolve_schedule(params())["activities"]
    assert {a: v["closure_days"] for a, v in acts.items()} == pytest.approx(CLOSURE_DAYS, rel=1e-12)


def test_closure_days_follow_inputs():
    # construction 18 months = 547.86375 days, demolition 6 months = 182.62125,
    # repair 3 months = 91.310625, bearings 4 days, joints 9 days
    acts = resolve_schedule(params(con_months=18, dem_months=6, mr_months=3, br_days=4, ej_days=9))["activities"]
    got = {a: v["closure_days"] for a, v in acts.items()}
    assert got == pytest.approx({**CLOSURE_DAYS, "initial_construction": 547.86375, "reconstruction": 547.86375,
                                 "reconstruction_demolition": 182.62125, "final_demolition": 182.62125,
                                 "major_repair": 91.310625, "bearing_replacement": 4,
                                 "expansion_joint_replacement": 9}, rel=1e-12)


def test_no_reconstruction_when_analysis_within_service_life():
    out = resolve_schedule(params(ap=10, sl=10))["activities"]
    assert out["reconstruction"]["years"] == out["reconstruction_demolition"]["years"] == []
    assert out["final_demolition"]["years"] == [10]
    assert out["reconstruction"]["spwf"] == 0


def test_input_not_changed():
    p = params()
    before = copy.deepcopy(p)
    resolve_schedule(p)
    assert p == before


# ---------------------------------------------------------------------------
# 2. SPWF
# ---------------------------------------------------------------------------
def test_spwf_counts_events_at_zero_rates():
    # r = 1 when inflation = discount = 0: each event's factor is 1
    out = resolve_schedule(params())["activities"]
    assert {a: v["spwf"] for a, v in out.items()} == {a: len(KEPT[a]) for a in KEPT}


@pytest.mark.parametrize("inflation, discount", [(5.15, 6.7), (4.0, 8.0), (6.0, 6.0)])
def test_spwf_sums_kept_years(inflation, discount):
    r = (1 + inflation / 100) / (1 + discount / 100)
    out = resolve_schedule(params(inflation=inflation, discount=discount))["activities"]
    for a in KEPT:
        assert out[a]["spwf"] == pytest.approx(sum(r ** y for y in KEPT[a]), rel=1e-12), a


def test_literal_spwf():
    # r = 1.04 / 1.08; periodic maintenance kept at 4 7 16 19 28:
    # 0.859881 + 0.767834 + 0.546705 + 0.488182 + 0.347591 = 3.010193
    out = resolve_schedule(params(inflation=4.0, discount=8.0))["activities"]
    assert round(out["periodic_maintenance"]["spwf"], 6) == 3.010193
    assert out["initial_construction"]["spwf"] == 1


# ---------------------------------------------------------------------------
# 3. Timeline
# ---------------------------------------------------------------------------
def test_timeline():
    r = 1.04 / 1.08
    tl = resolve_schedule(params(inflation=4.0, discount=8.0))["timeline"]
    years = sorted({y for ys in SCHEDULED.values() for y in ys})
    assert list(tl) == years
    for y in years:
        assert tl[y]["pwf"] == pytest.approx(r ** y, rel=1e-12)
        assert tl[y]["activities"] == [a for a in KEPT if y in KEPT[a]]
        assert tl[y]["dropped"] == [a for a in DROPPED if y in DROPPED[a]]
    assert tl[10] == {"pwf": tl[10]["pwf"], "activities": ["routine_inspection"],
                      "dropped": ["periodic_maintenance"]}


# ---------------------------------------------------------------------------
# 4. Example input
# ---------------------------------------------------------------------------
def example_params():
    from examples.from_dict.Input import Input
    p = copy.deepcopy(Input["maintenance_and_stage_parameters"])
    p["general"] = copy.deepcopy(Input["general_parameters"])
    return p


def test_example_clashes():
    # Construction 1.5 years: the major repair (every 60 years) is at 61.5 for 3 months,
    # and periodic maintenance (every 5 years) falls on 61.5 too -> dropped.
    # Routine inspections are dropped on every major inspection year (both every 5 / 1 years).
    out = resolve_schedule(example_params())["activities"]
    assert out["major_repair"]["years"] == [61.5]
    assert out["periodic_maintenance"]["dropped_years"] == [61.5]
    mi = set(out["major_inspection"]["years"])
    assert set(out["routine_inspection"]["dropped_years"]) == mi
    assert not mi & set(out["routine_inspection"]["years"])
    for a in ("major_inspection", "major_repair", "bearing_replacement", "expansion_joint_replacement",
              "initial_construction", "reconstruction_demolition", "reconstruction", "final_demolition"):
        assert out[a]["dropped_years"] == [], a


# ---------------------------------------------------------------------------
# 5. Report tables
# ---------------------------------------------------------------------------
import json
import os
from pathlib import Path

from three_ps_lcca_core.core.stage_cost_v2.report import write_report

TEMPLATE = Path(__file__).resolve().parents[1] / "report" / "template" / "schedule_report.json"
INTERVALS = {"routine_inspection": 3, "periodic_maintenance": 3, "major_inspection": 6, "major_repair": 4,
             "bearing_replacement": 5, "expansion_joint_replacement": 20}
# Construction and demolition 12 months = 1 year, major repair 12 months, joints/bearings 1 day


@pytest.fixture
def tables():
    t = {}
    resolve_schedule(params(inflation=4.0, discount=8.0), t)
    return t


def test_tables_do_not_change_result():
    p = params(inflation=4.0, discount=8.0)
    t = {}
    assert resolve_schedule(p, t) == resolve_schedule(p)
    assert list(t) == ["inputs", "activities", "timeline"]
    assert all(t[k]["_notes"] for k in t)


def test_report_inputs_rows(tables):
    rows = {r["Key"]: r["Value"] for r in tables["inputs"]["rows"]}
    assert rows == {"analysis_period_years": 30, "service_life_years": 10, "construction_period_months": 12,
                    "demolition_duration_in_months": 12, "inflation_rate_percent": 4.0,
                    "discount_rate_percent": 8.0, "r": round(1.04 / 1.08, 6)}


def test_report_activity_rows(tables):
    r = 1.04 / 1.08
    rows = tables["activities"]["rows"]
    assert [row["Activity"] for row in rows] == list(SCHEDULED)
    for row in rows:
        a = row["Activity"]
        assert row == {"Activity": a, "Interval_Years": INTERVALS.get(a),
                       "Closure_Days": round(CLOSURE_DAYS[a], 4), "Events": len(KEPT[a]),
                       "Dropped_Events": len(DROPPED[a]),
                       "SPWF": round(sum(r ** y for y in KEPT[a]), 6)}


def test_report_timeline_rows(tables):
    r = 1.04 / 1.08
    years = sorted({y for ys in SCHEDULED.values() for y in ys})
    assert tables["timeline"]["rows"] == [
        {"Year": y, "PWF": round(r ** y, 6), "Activities": [a for a in KEPT if y in KEPT[a]],
         "Dropped": [a for a in DROPPED if y in DROPPED[a]]} for y in years]


def test_write_report(tables, tmp_path):
    path = tmp_path / "out" / "schedule_report.json"
    write_report(tables, str(path))
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["report_title"] == "Stage Cost Timeline and SPWF Report"
    assert data["tables"] == json.loads(json.dumps(tables))


def test_template_is_the_hand_case(tables):
    # The template holds the hand case above, so its values are checked too
    with open(TEMPLATE, encoding="utf-8") as f:
        assert json.load(f)["tables"] == json.loads(json.dumps(tables))


# ---------------------------------------------------------------------------
# 6. Through the full analysis
# ---------------------------------------------------------------------------
def test_full_analysis_writes_schedule_report(tmp_path, monkeypatch):
    from examples.from_dict.Input import Input
    from examples.from_dict.wpi import wpi
    from three_ps_lcca_core.core.main import run_full_lcc_analysis
    monkeypatch.chdir(tmp_path)
    run_full_lcc_analysis(copy.deepcopy(Input), wpi, report=True)
    data = json.loads((tmp_path / "report" / "schedule_report.json").read_text(encoding="utf-8"))
    rows = {r["Activity"]: r for r in data["tables"]["activities"]["rows"]}
    expected = resolve_schedule(example_params())["activities"]
    for a, v in expected.items():
        assert rows[a]["SPWF"] == round(v["spwf"], 6), a
    assert rows["periodic_maintenance"]["Dropped_Events"] == 1
    (year,) = [t for t in data["tables"]["timeline"]["rows"] if "periodic_maintenance" in t["Dropped"]]
    assert year["Year"] == 61.5


def test_full_analysis_no_report_writes_nothing(tmp_path, monkeypatch):
    from examples.from_dict.Input import Input
    from examples.from_dict.wpi import wpi
    from three_ps_lcca_core.core.main import run_full_lcc_analysis
    monkeypatch.chdir(tmp_path)
    run_full_lcc_analysis(copy.deepcopy(Input), wpi, report=False)
    assert os.listdir(tmp_path) == []
