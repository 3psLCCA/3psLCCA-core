"""Integrity tests for stage cost v2 step 1: the conflict-free timeline and the SPWF of each activity.

Expected years are worked out by hand below, never by calling the code under test.

Hand case (H): analysis period 30, service life 10, construction 12 months, demolition 12 months.
    Cycle = construction 1 + use 10 + demolition 1 = 12 years.
    Every activity is at the year it starts; spans are half-open [start, end). Construction spans
    [0,1), [12,13), [24,25); demolition starts at the end of each service life, 11 and 23 (spans
    [11,12), [23,24)); the rebuild starts as it ends, at 12 and 24; the rebuild at 24 is done at 25 <
    final demolition start 29. Final demolition at 29 (span [29,30), ending at the analysis period). Use-stage events: op start + k x interval,
    k x interval < service life, year < 29 (use ends where the final demolition starts).
        routine inspection   every 3: 4 7 10 | 16 19 22 | 28
        periodic maintenance every 3: 4 7 10 | 16 19 22 | 28
        major inspection     every 6: 7 | 19
        major repair every 4, 12 months: 5 9 | 17 21   (spans [5,6) [9,10) [17,18) [21,22))
        bearings     every 5, 1 day:  6 | 18
        joints       every 20: none (20 is not < service life 10)
    Clashes:
        major repair blocks periodic maintenance: 10 and 22 sit on the open end of a repair span -> kept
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
    "demolition": [11, 23],
    "reconstruction": [12, 24],
    "final_demolition": [29],
    "routine_inspection": [4, 7, 10, 16, 19, 22, 28],
    "periodic_maintenance": [4, 7, 10, 16, 19, 22, 28],
    "major_inspection": [7, 19],
    "major_repair": [5, 9, 17, 21],
    "bearing_replacement": [6, 18],
    "expansion_joint_replacement": [],
}
KEPT = {**SCHEDULED,
        "routine_inspection": [4, 10, 16, 22, 28]}
DROPPED = {a: [y for y in SCHEDULED[a] if y not in KEPT[a]] for a in SCHEDULED}
# Days the bridge is closed per event: months x 365.2425 / 12, bearings and joints in days.
# Construction, demolition and the 12-month repair are each 365.2425 days; inspections and maintenance
# have no duration (None, shown as '-').
CLOSURE_DAYS = {"initial_construction": 365.2425, "demolition": 365.2425,
                "reconstruction": 365.2425, "final_demolition": 365.2425,
                "routine_inspection": None, "periodic_maintenance": None, "major_inspection": None,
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


def days(d):
    return None if d is None else round(d, 4)


def test_closure_days():
    acts = resolve_schedule(params())["activities"]
    assert {a: days(v["closure_days"]) for a, v in acts.items()} == {a: days(d) for a, d in CLOSURE_DAYS.items()}


def test_closure_days_follow_inputs():
    # construction 18 months = 547.86375 days, demolition 6 months = 182.62125,
    # repair 3 months = 91.310625, bearings 4 days, joints 9 days
    acts = resolve_schedule(params(con_months=18, dem_months=6, mr_months=3, br_days=4, ej_days=9))["activities"]
    got = {a: days(v["closure_days"]) for a, v in acts.items()}
    want = {**CLOSURE_DAYS, "initial_construction": 547.86375, "reconstruction": 547.86375,
            "demolition": 182.62125, "final_demolition": 182.62125,
            "major_repair": 91.310625, "bearing_replacement": 4,
            "expansion_joint_replacement": 9}
    assert got == {a: days(d) for a, d in want.items()}


def test_no_reconstruction_when_analysis_within_service_life():
    out = resolve_schedule(params(ap=10, sl=10))["activities"]
    assert out["reconstruction"]["years"] == out["demolition"]["years"] == []
    assert out["final_demolition"]["years"] == [9]  # starts 12 months before the end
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
    # r = 1.04 / 1.08; periodic maintenance kept at 4 7 10 16 19 22 28:
    # 0.859881 + 0.767834 + 0.685640 + 0.546705 + 0.488182 + 0.435924 + 0.347591 = 4.131757
    out = resolve_schedule(params(inflation=4.0, discount=8.0))["activities"]
    assert round(out["periodic_maintenance"]["spwf"], 6) == 4.131757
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
    assert tl[7] == {"pwf": tl[7]["pwf"], "activities": ["periodic_maintenance", "major_inspection"],
                     "dropped": ["routine_inspection"]}


# ---------------------------------------------------------------------------
# 4. Example input
# ---------------------------------------------------------------------------
def example_params():
    from examples.from_dict.Input import Input
    p = copy.deepcopy(Input["maintenance_and_stage_parameters"])
    p["general"] = copy.deepcopy(Input["general_parameters"])
    return p


def test_example_clashes():
    # Construction and demolition 0 months: the major repair (every 60 years) is at 60 for 3 months,
    # and periodic maintenance (every 5 years) falls on 60 too -> dropped.
    # 0-month demolition and rebuild at 100 take no time, so they block nothing.
    # Routine inspections are dropped on every major inspection year (both every 5 / 1 years).
    out = resolve_schedule(example_params())["activities"]
    assert out["major_repair"]["years"] == [60]
    assert out["periodic_maintenance"]["dropped_years"] == [60]
    mi = set(out["major_inspection"]["years"])
    assert set(out["routine_inspection"]["dropped_years"]) == mi
    assert not mi & set(out["routine_inspection"]["years"])
    for a in ("major_inspection", "major_repair", "bearing_replacement", "expansion_joint_replacement",
              "initial_construction", "demolition", "reconstruction", "final_demolition"):
        assert out[a]["dropped_years"] == [], a


# ---------------------------------------------------------------------------
# 5. Report tables
# ---------------------------------------------------------------------------
import json
import os
from pathlib import Path

from three_ps_lcca_core.core.stage_cost_v2.report import report_data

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
                       "Closure_Days": days(CLOSURE_DAYS[a]), "Events": len(KEPT[a]),
                       "Dropped_Events": len(DROPPED[a]),
                       "SPWF": round(sum(r ** y for y in KEPT[a]), 6)}


def test_report_timeline_rows(tables):
    r = 1.04 / 1.08
    years = sorted({y for ys in SCHEDULED.values() for y in ys})
    assert tables["timeline"]["rows"] == [
        {"Year": y, "PWF": round(r ** y, 6), "Activities": [a for a in KEPT if y in KEPT[a]],
         "Duration_Days": [days(CLOSURE_DAYS[a]) for a in KEPT if y in KEPT[a]],
         "Dropped": [a for a in DROPPED if y in DROPPED[a]]} for y in years]


def test_report_data(tables):
    data = report_data(tables)
    assert data["report_title"] == "Stage Cost Timeline and SPWF Report"
    assert data["tables"] == json.loads(json.dumps(tables))


def test_template_is_the_hand_case(tables):
    # The template holds the hand case above, so its values are checked too
    with open(TEMPLATE, encoding="utf-8") as f:
        assert json.load(f)["tables"] == json.loads(json.dumps(tables))


# ---------------------------------------------------------------------------
# 6. Through the full analysis
# ---------------------------------------------------------------------------
def test_full_analysis_returns_schedule_report(tmp_path, monkeypatch):
    from examples.from_dict.Input import Input
    from examples.from_dict.wpi import wpi
    from three_ps_lcca_core.core.main import run_full_lcc_analysis
    monkeypatch.chdir(tmp_path)
    data = run_full_lcc_analysis(copy.deepcopy(Input), wpi, report=True)["report"]["schedule_report"]
    assert os.listdir(tmp_path) == []  # files only in debug mode
    rows = {r["Activity"]: r for r in data["tables"]["activities"]["rows"]}
    expected = resolve_schedule(example_params())["activities"]
    for a, v in expected.items():
        assert rows[a]["SPWF"] == round(v["spwf"], 6), a
    assert rows["periodic_maintenance"]["Dropped_Events"] == 1
    (year,) = [t for t in data["tables"]["timeline"]["rows"] if "periodic_maintenance" in t["Dropped"]]
    assert year["Year"] == 60


def test_full_analysis_no_report_writes_nothing(tmp_path, monkeypatch):
    from examples.from_dict.Input import Input
    from examples.from_dict.wpi import wpi
    from three_ps_lcca_core.core.main import run_full_lcc_analysis
    monkeypatch.chdir(tmp_path)
    assert "report" not in run_full_lcc_analysis(copy.deepcopy(Input), wpi, report=False)
    assert os.listdir(tmp_path) == []


# ---------------------------------------------------------------------------
# 7. Edge cases (boundaries, fractional months, long repairs)
# ---------------------------------------------------------------------------
def test_rebuild_after_fractional_demolition_is_kept():
    # Demolition 5 months; cycle = 1 + 10 + 5/12. Demolitions start 11, 22 5/12, 33 10/12;
    # rebuilds start as they end: 11 5/12, 22 10/12, 34 3/12, each done before the
    # final demolition at 36 - 5/12 = 35 7/12. Demolition then rebuild is a sequence.
    out = resolve_schedule(params(ap=36, dem_months=5))["activities"]
    assert out["demolition"]["years"] == pytest.approx([11, 22 + 5 / 12, 33 + 10 / 12])
    assert out["reconstruction"]["dropped_years"] == []
    assert out["reconstruction"]["years"] == pytest.approx([11 + 5 / 12, 22 + 10 / 12, 34.25])


def test_rebuild_done_exactly_at_final_demolition_is_in_time():
    # ap 26: final demolition starts 25. Cycle 2 demolition starts 23, rebuild [24,25) done at 25,
    # as the final demolition starts -> a sequence, so the reconstruction happens.
    out = resolve_schedule(params(ap=26))["activities"]
    assert out["demolition"]["years"] == [11, 23]
    assert out["reconstruction"]["years"] == [12, 24]
    assert out["final_demolition"]["years"] == [25]
    assert out["major_repair"]["years"] == [5, 9, 17, 21]


def test_repair_ending_at_demolition_start_is_kept():
    # Every 8 for 24 months: 9 spans [9,11], ends as demolition [11,12] starts -> sequence.
    # Cycle 2: 13 + 8 = 21 >= final demolition 19 -> none.
    out = resolve_schedule(params(ap=20, mr=8, mr_months=24))["activities"]["major_repair"]
    assert out["years"] == [9] and out["dropped_years"] == []


def test_repair_running_into_final_demolition_is_dropped():
    # Every 4 for 30 months; final demolition [23,24].
    # 5 [5,7.5] kept, 9 [9,11.5] hits demolition [11,12], 17 [17,19.5] kept, 21 [21,23.5] hits [23,24].
    out = resolve_schedule(params(ap=24, mr=4, mr_months=30))["activities"]["major_repair"]
    assert out["years"] == [5, 17] and out["dropped_years"] == [9, 21]


def test_interval_equal_to_or_over_service_life_gives_no_events():
    out = resolve_schedule(params(ri=10, ej=11))["activities"]
    assert out["routine_inspection"]["years"] == out["routine_inspection"]["dropped_years"] == []
    assert out["expansion_joint_replacement"]["years"] == []


def test_service_life_not_a_multiple_of_interval():
    # SL 10.5, cycle 12.5. Cycle 1: op 1 -> 4.5, 8 (10.5 is not < 10.5); demolition 11.5.
    # Cycle 2: op 13.5 -> 17, 20.5; demolition 24, rebuild done 26 < 29. Cycle 3: op 26 -> 29.5 >= 29.
    out = resolve_schedule(params(sl=10.5, ri=3.5))["activities"]
    assert out["routine_inspection"]["years"] == [4.5, 8, 17, 20.5]
    assert out["demolition"]["years"] == [11.5, 24]
    assert out["reconstruction"]["years"] == [12.5, 25]


def test_seven_month_construction_and_demolition():
    # Cycle = 7/12 + 10 + 7/12 = 11 2/12. Demolitions 10 7/12, 21 9/12, 32 11/12;
    # rebuilds 11 2/12, 22 4/12, 33 6/12 (last done 34 1/12 < final 39 5/12).
    out = resolve_schedule(params(ap=40, con_months=7, dem_months=7))["activities"]
    assert out["demolition"]["years"] == pytest.approx([10 + 7 / 12, 21.75, 32 + 11 / 12])
    assert out["reconstruction"]["years"] == pytest.approx([11 + 2 / 12, 22 + 4 / 12, 33.5])
    assert out["reconstruction"]["dropped_years"] == []
    assert out["final_demolition"]["years"] == pytest.approx([39 + 5 / 12])


def test_zero_month_demolition_keeps_rebuild():
    # Cycle = 1 + 10 + 0 = 11. Demolition (instant) at 11 and 22, rebuild [11,12] and [22,23];
    # both done before the final demolition at 30. Cycle 3 would be done at 34 -> no rebuild.
    out = resolve_schedule(params(dem_months=0))["activities"]
    assert out["demolition"]["years"] == [11, 22]
    assert out["reconstruction"]["years"] == [11, 22]
    assert out["final_demolition"]["years"] == [30]


def test_zero_month_construction_keeps_rebuild():
    # Cycle = 0 + 10 + 1 = 11. Demolition [10,11] and [21,22]; rebuild (instant) at 11 and 22,
    # before the final demolition at 29.
    out = resolve_schedule(params(con_months=0))["activities"]
    assert out["demolition"]["years"] == [10, 21]
    assert out["reconstruction"]["years"] == [11, 22]


def test_repair_blocks_overlapping_repair():
    # Every 2 years for 30 months. Cycle 1 (op 1): 3 [3,5.5) kept, 5 overlaps it, 7 [7,9.5) kept,
    # 9 [9,11.5) runs into demolition [11,12). Cycle 2 (op 13): 15 kept, 17 overlaps, 19 kept,
    # 21 runs into [23,24). Cycle 3 (op 25): 27 [27,29.5) runs into final demolition [29,30).
    # Maintenance every 3: 4, 16 inside a kept repair, 7, 19 at a repair start -> dropped;
    # 10 and 22 come after the kept repair ended, 28 is only under a dropped repair -> kept.
    out = resolve_schedule(params(mr=2, mr_months=30))["activities"]
    assert out["major_repair"]["years"] == [3, 7, 15, 19]
    assert out["major_repair"]["dropped_years"] == [5, 9, 17, 21, 27]
    assert out["periodic_maintenance"]["years"] == [10, 22, 28]
    assert out["periodic_maintenance"]["dropped_years"] == [4, 7, 16, 19]


def test_zero_construction_and_demolition_no_double_demolition():
    # Maintenance-only study: 0-month construction and demolition. The demolition at 20
    # would fall on the final demolition at 20, so that cycle is the final demolition only.
    out = resolve_schedule(params(ap=20, sl=10, con_months=0, dem_months=0))["activities"]
    assert out["demolition"]["years"] == [10]
    assert out["reconstruction"]["years"] == [10]
    assert out["final_demolition"]["years"] == [20]
    # 0-duration activities block nothing: repairs every 4 years all go ahead
    assert out["major_repair"]["years"] == [4, 8, 14, 18]
