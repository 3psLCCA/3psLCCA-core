"""Blind, black-box robustness tests for run_full_lcc_analysis.

Every case starts from a deep copy of the fixed test inputs (fixed_inputs.Input /
Input_global), applies one or more mutations and checks one of three expectations:

  OK      -> must run and return finite numbers + a sane cash_flow
  RAISE   -> must raise a clear ValueError / TypeError / KeyError
  EITHER  -> may raise a clear exception, but must never return NaN/inf or insane years

Run with:  PYTHONPATH=src python -m pytest test/test_inputs_blind.py -q -p no:cacheprovider -rf
"""

import copy
import math
import threading

import pytest

from three_ps_lcca_core.core.main import run_full_lcc_analysis
from three_ps_lcca_core.constants import DAYS_IN_YEAR, DAYS_PER_MONTH
from fixed_inputs.Input import Input
from fixed_inputs.Input_global import Input_global
from fixed_inputs.wpi import wpi as WPI


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

OK, RAISE, EITHER = "ok", "raise", "either"
CLEAR_ERRORS = (ValueError, TypeError, KeyError)
TIMEOUT_S = 90

# construction costs are a section of the input (same values in both examples)
CC = copy.deepcopy(Input["construction_costs"])

BASES = {"L": Input, "G": Input_global}

GP = ("general_parameters",)
TR = ("traffic_and_road_data",)
VD = TR + ("vehicle_data",)
AI = TR + ("road_and_detour",)
SEV = TR + ("accident_severity_distribution",)
MSP = ("maintenance_and_stage_parameters",)
USC = MSP + ("stage_costs",)
RI = USC + ("routine", "inspection")
RM = USC + ("routine", "maintenance")
MI = USC + ("major", "inspection")
MR = USC + ("major", "repair")
BJ = USC + ("replacement_of_bearings",)
EJ = USC + ("replacement_of_expansion_joints",)
EOL = MSP + ("end_of_life_stage_costs", "demolition_and_disposal")
RUC = ("daily_road_user_cost_with_vehicular_emissions",)
REHAB = "interval_in_years"


class _Del:
    def __repr__(self):
        return "DEL"


DEL = _Del()


class Rename:
    def __init__(self, new):
        self.new = new


def apply(d, path, value):
    """Set / delete / rename d[path]. Path may address a dict key or list index."""
    *parents, last = path
    node = d
    for p in parents:
        node = node[p]
    if value is DEL:
        del node[last]
    elif isinstance(value, Rename):
        node[value.new] = node.pop(last)
    else:
        node[last] = value


def build(base, muts=()):
    data = copy.deepcopy(BASES[base]) if isinstance(base, str) else copy.deepcopy(base)
    for path, value in muts:
        apply(data, path, value)
    return data


def call(inp, cc="default", wpi="default", debug=False, timeout=TIMEOUT_S):
    """Call the engine in a daemon thread so a hang fails instead of blocking the suite.
    cc, when given, replaces inp["construction_costs"] (DEL removes the section)."""
    if not (isinstance(cc, str) and cc == "default"):
        inp = dict(inp)
        if cc is DEL:
            inp.pop("construction_costs", None)
        else:
            inp["construction_costs"] = cc
    w = copy.deepcopy(WPI) if wpi == "default" else wpi
    box = {}

    def target():
        try:
            box["result"] = run_full_lcc_analysis(inp, wpi=w, debug=debug)
        except BaseException as e:  # noqa: BLE001
            box["error"] = e

    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        pytest.fail(f"HANG: engine did not return within {timeout}s")
    if "error" in box:
        raise box["error"]
    return box["result"]


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def walk_numbers(obj, path="results"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_numbers(v, f"{path}[{k!r}]")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            yield from walk_numbers(v, f"{path}[{i}]")
    elif _is_num(obj):
        yield path, obj


def analysis_period_of(inp):
    try:
        ap = inp["general_parameters"]["analysis_period_years"]
        return float(ap) if _is_num(ap) and math.isfinite(ap) else None
    except Exception:
        return None


def assert_sane(results, inp):
    assert isinstance(results, dict), f"result is {type(results).__name__}, not dict"
    bad = [(p, v) for p, v in walk_numbers(results) if not math.isfinite(v)]
    assert not bad, f"non-finite values: {bad[:5]}"
    assert "cash_flow" in results, "results has no cash_flow"
    cf = results["cash_flow"]
    assert isinstance(cf, dict) and set(cf) == {"all_components", "years"}, "cash_flow keys"
    assert cf["years"], "cash_flow years empty"
    for a, items in cf["all_components"].items():
        for c, v in items.items():
            assert _is_num(v) and math.isfinite(v), f"component {a}.{c} = {v!r}"
    ap = analysis_period_of(inp)
    for k, entry in cf["years"].items():
        y = float(k)
        assert math.isfinite(y), f"non-finite cash_flow year {k!r}"
        assert y >= -1e-9, f"cash_flow year {k!r} < 0"
        if ap is not None:
            assert y <= ap + 1e-6, f"cash_flow year {k!r} > analysis period {ap}"
        assert isinstance(entry, dict), f"cash_flow[{k!r}] not a dict"
        if "clash_detected" in entry:
            assert isinstance(entry["clash_detected"], bool)
        for name in ("pwf", "inflation_factor"):
            if name in entry:
                assert _is_num(entry[name]) and math.isfinite(entry[name]), f"{name} bad at {k!r}"
        for a in entry["activities"]:
            assert a in cf["all_components"], f"activity {a} at {k!r} has no costs"
    return results


def check(expect, inp, **kw):
    if expect == RAISE:
        with pytest.raises(CLEAR_ERRORS):
            call(inp, **kw)
    elif expect == OK:
        assert_sane(call(inp, **kw), inp)
    else:  # EITHER
        try:
            res = call(inp, **kw)
        except CLEAR_ERRORS + (OverflowError,):
            return
        assert_sane(res, inp)


def case(id_, base, muts, expect, **kw):
    return pytest.param(base, muts, expect, kw, id=id_)


NAN, INF = float("nan"), float("inf")


# ---------------------------------------------------------------------------
# 0. Baselines
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("base", ["L", "G"])
def test_baseline_runs_and_is_sane(base):
    inp = build(base)
    assert_sane(call(inp), inp)


@pytest.mark.parametrize("base", ["L", "G"])
def test_input_dict_not_mutated(base):
    # ASSUMPTION: the engine must not modify the caller's input dict
    inp = build(base)
    snap = copy.deepcopy(inp)
    call(inp)
    assert inp == snap


@pytest.mark.parametrize("base", ["L", "G"])
def test_deterministic(base):
    r1 = call(build(base))
    r2 = call(build(base))
    assert r1 == r2


@pytest.mark.parametrize("bad", [None, {}, [], "Input", 42], ids=["None", "empty", "list", "str", "int"])
def test_whole_input_garbage(bad):
    with pytest.raises(CLEAR_ERRORS):
        call(bad)


# ---------------------------------------------------------------------------
# 1. Spelling / missing / extra keys
# ---------------------------------------------------------------------------

SPELLING = [
    case("L-misspell-construction_period_month", "L",
         [(GP + ("construction_period_months",), Rename("construction_period_month"))], RAISE),
    case("G-misspell-construction_period_month", "G",
         [(GP + ("construction_period_months",), Rename("construction_period_month"))], RAISE),
    case("L-misspell-servce_life_years", "L",
         [(GP + ("service_life_years",), Rename("servce_life_years"))], RAISE),
    case("G-misspell-servce_life_years", "G",
         [(GP + ("service_life_years",), Rename("servce_life_years"))], RAISE),
    # ASSUMPTION: the correct English spelling is NOT an accepted alias -> missing key -> raise
    case("L-repair-rehabilitation-spelling", "L", [(MR + (REHAB,), Rename(
        "interval_for_repair_and_rehabilitation_in_years"))], RAISE),
    case("L-major-inspection-rehabilitation-spelling", "L", [(MI + (REHAB,), Rename(
        "interval_for_repair_and_rehabilitation_in_years"))], RAISE),
    case("L-wrong-case-Service_Life_Years", "L",
         [(GP + ("service_life_years",), Rename("Service_Life_Years"))], RAISE),
    case("G-wrong-case-General_Parameters", "G", [(GP, Rename("General_Parameters"))], RAISE),
    case("L-wrong-case-vehicle-Small_Cars", "L", [(VD + ("small_cars",), Rename("Small_Cars"))], RAISE),
    case("L-misspell-vehicles_per_days", "L",
         [(VD + ("big_cars", "vehicles_per_day"), Rename("vehicles_per_days"))], RAISE),
    case("G-misspell-total_daily_RUC", "G", [(RUC + ("total_daily_ruc",), Rename("total_daily_RUC"))], RAISE),
    case("L-misspell-severity-fatall", "L", [(SEV + ("fatal_percent",), Rename("fatall_percent"))], RAISE),
    case("L-misspell-end_of_life_stage_cost", "L",
         [(MSP + ("end_of_life_stage_costs",), Rename("end_of_life_stage_cost"))], RAISE),
    case("L-misspell-bearing-block", "L",
         [(BJ, Rename("replacement_of_bearing"))], RAISE),
    # ASSUMPTION: unknown extra keys are ignored (possibly with a warning)
    case("L-extra-top-level-key", "L", [(("zzz_unknown",), {"a": 1})], OK),
    case("G-extra-general-key", "G", [(GP + ("colour",), "blue")], RAISE),  # unknown keys are rejected (catches misspellings)
    case("L-extra-additional-input-key", "L", [(AI + ("lane_count",), 4)], RAISE),  # unknown keys are rejected (catches misspellings)
    case("L-extra-key-in-repair", "L", [(MR + ("contractor",), "ACME")], RAISE),  # unknown keys are rejected (catches misspellings)
]

MISSING_BLOCKS = [
    case("L-missing-general_parameters", "L", [(GP, DEL)], RAISE),
    case("G-missing-general_parameters", "G", [(GP, DEL)], RAISE),
    case("L-missing-maintenance_block", "L", [(MSP, DEL)], RAISE),
    case("G-missing-maintenance_block", "G", [(MSP, DEL)], RAISE),
    case("L-missing-stage_costs", "L", [(USC, DEL)], RAISE),
    case("L-missing-end_of_life", "L", [(MSP + ("end_of_life_stage_costs",), DEL)], RAISE),
    case("L-missing-routine", "L", [(USC + ("routine",), DEL)], RAISE),
    case("L-missing-major", "L", [(USC + ("major",), DEL)], RAISE),
    case("G-missing-bearing-block", "G", [(BJ, DEL)], RAISE),
    case("G-missing-expansion-joint-block", "G", [(EJ, DEL)], RAISE),
    case("G-old-combined-replacement-key", "G",
         [(BJ, Rename("replacement_costs_for_bearing_and_expansion_joint")), (EJ, DEL)], RAISE),
    case("L-missing-routine-inspection", "L", [(RI, DEL)], RAISE),
    case("L-missing-major-repair", "L", [(MR, DEL)], RAISE),
    case("L-missing-demolition", "L", [(EOL, DEL)], RAISE),
    case("L-missing-traffic-block", "L", [(TR, DEL)], RAISE),
    case("L-missing-vehicle_data", "L", [(VD, DEL)], RAISE),
    case("L-missing-road_and_detour", "L", [(AI, DEL)], RAISE),
    case("L-missing-severity", "L", [(SEV, DEL)], RAISE),
    case("G-missing-daily-ruc-block", "G", [(RUC, DEL)], RAISE),
    case("G-missing-total_carbon_emission", "G", [(RUC + ("total_carbon_emission",), DEL)], RAISE),
    case("G-missing-total_emission_kgCO2e", "G",
         [(RUC + ("total_carbon_emission", "total_emission_kgCO2e"), DEL)], RAISE),
    case("G-missing-total_daily_ruc", "G", [(RUC + ("total_daily_ruc",), DEL)], RAISE),
    case("L-block-is-None-stage_costs", "L", [(USC, None)], RAISE),
    case("L-block-is-list-vehicle_data", "L", [(VD, [])], RAISE),
    case("G-block-is-string-general", "G", [(GP, "general")], RAISE),
]


@pytest.mark.parametrize("base,muts,expect,kw", SPELLING + MISSING_BLOCKS)
def test_spelling_and_blocks(base, muts, expect, kw):
    check(expect, build(base, muts), **kw)


def _leaves(d, prefix=()):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from _leaves(v, prefix + (k,))
        else:
            yield prefix + (k,)


GP_KEYS = list(Input["general_parameters"])
MAINT_LEAVES = list(_leaves(Input["maintenance_and_stage_parameters"], MSP))
AI_KEYS = list(Input["traffic_and_road_data"]["road_and_detour"])


@pytest.mark.parametrize("base", ["L", "G"])
@pytest.mark.parametrize("key", GP_KEYS)
def test_missing_general_parameter(base, key):
    # ASSUMPTION: every general parameter is required (including the mode flag)
    check(RAISE, build(base, [(GP + (key,), DEL)]))


def test_day_constants():
    # Gregorian year, month = year / 12
    assert DAYS_IN_YEAR == 365.2425
    assert DAYS_PER_MONTH == pytest.approx(DAYS_IN_YEAR / 12)


@pytest.mark.parametrize("old_key,val", [("days_per_month", 30), ("currency_conversion", 88.73),
                                         ("social_cost_of_carbon_per_mtco2e", 86.4),
                                         ("working_days_per_month", 26)])
def test_removed_general_fields_rejected(old_key, val):
    check(RAISE, build("L", [(GP + (old_key,), val)]))


@pytest.mark.parametrize("path", MAINT_LEAVES, ids=["/".join(p[2:]) for p in MAINT_LEAVES])
def test_missing_maintenance_leaf(path):
    # ASSUMPTION: every key shown in the example maintenance block is required
    check(RAISE, build("L", [(path, DEL)]))


@pytest.mark.parametrize("key", AI_KEYS)
def test_missing_additional_input(key):
    # ASSUMPTION: every road_and_detour key in the example is required
    check(RAISE, build("L", [(AI + (key,), DEL)]))


@pytest.mark.parametrize("key", ["vehicles_per_day", "kgCO2e_per_km", "accident_share_percent"])
def test_missing_vehicle_field(key):
    check(RAISE, build("L", [(VD + ("small_cars", key), DEL)]))


def test_missing_pwr_on_hcv():
    # ASSUMPTION: power_weight_ratio is required for hcv/mcv
    check(RAISE, build("L", [(VD + ("hcv", "power_weight_ratio"), DEL)]))


# ---------------------------------------------------------------------------
# 2. Types in general parameters
# ---------------------------------------------------------------------------

NUMERIC_GP = [k for k in GP_KEYS if k != "use_global_road_user_calculations"]
BAD_TYPES = {
    "str": "18", "None": None, "list": [5], "dict": {"v": 5}, "bool": True,
    "nan": NAN, "inf": INF, "-inf": -INF,
}


@pytest.mark.parametrize("base", ["L", "G"])
@pytest.mark.parametrize("bad", list(BAD_TYPES), ids=list(BAD_TYPES))
@pytest.mark.parametrize("key", NUMERIC_GP)
def test_general_param_bad_type(base, key, bad):
    # ASSUMPTION: strict typing; numeric strings are not coerced, bools are not numbers,
    # NaN/inf never accepted
    check(RAISE, build(base, [(GP + (key,), BAD_TYPES[bad])]))


@pytest.mark.parametrize("base", ["L", "G"])
@pytest.mark.parametrize("val", [None, "true", "True", 1, 0, "False", [True]],
                         ids=["None", "str-true", "str-True", "int-1", "int-0", "str-False", "list"])
def test_use_global_flag_bad_type(base, val):
    # ASSUMPTION: the mode flag must be a real bool
    check(RAISE, build(base, [(GP + ("use_global_road_user_calculations",), val)]))


# ---------------------------------------------------------------------------
# 3. Value ranges in general parameters
# ---------------------------------------------------------------------------

GP_VALUES = [
    case("service_life-0", "L", [(GP + ("service_life_years",), 0)], RAISE),
    case("service_life-neg", "G", [(GP + ("service_life_years",), -10)], RAISE),
    case("analysis_period-0", "L", [(GP + ("analysis_period_years",), 0)], RAISE),
    case("analysis_period-neg", "G", [(GP + ("analysis_period_years",), -150)], RAISE),
    # 0 allowed: a study of maintenance and repairs only
    case("construction-0", "L", [(GP + ("construction_period_months",), 0)], OK),
    case("construction-neg", "G", [(GP + ("construction_period_months",), -3)], RAISE),
    case("scc-0", "L", [(GP + ("social_cost_of_carbon_per_tco2e",), 0)], OK),
    case("scc-neg", "G", [(GP + ("social_cost_of_carbon_per_tco2e",), -7666.272)], RAISE),
    case("scc-tiny", "G", [(GP + ("social_cost_of_carbon_per_tco2e",), 1e-12)], OK),
    case("scc-str", "L", [(GP + ("social_cost_of_carbon_per_tco2e",), "7666")], RAISE),
    case("scc-old-name-only", "L", [(GP + ("social_cost_of_carbon_per_tco2e",), DEL),
                                    (GP + ("social_cost_of_carbon_per_mtco2e",), 86.4)], RAISE),
    # rates
    case("discount-eq-inflation", "L", [(GP + ("discount_rate_percent",), 5.15)], OK),
    case("discount-eq-inflation-G", "G", [(GP + ("inflation_rate_percent",), 6.7)], OK),
    case("discount-0", "G", [(GP + ("discount_rate_percent",), 0)], OK),
    case("all-rates-0", "L", [(GP + ("discount_rate_percent",), 0), (GP + ("inflation_rate_percent",), 0),
                              (GP + ("interest_rate_percent",), 0)], OK),
    # ASSUMPTION: negative nominal discount rate may be rejected, but must not yield inf/NaN
    case("discount-neg-5", "G", [(GP + ("discount_rate_percent",), -5)], EITHER),
    case("discount-minus-100", "L", [(GP + ("discount_rate_percent",), -100)], RAISE),
    case("discount-minus-150", "G", [(GP + ("discount_rate_percent",), -150)], RAISE),
    case("inflation-minus-100", "G", [(GP + ("inflation_rate_percent",), -100)], EITHER),
    case("inflation-neg-deflation", "L", [(GP + ("inflation_rate_percent",), -2)], RAISE),  # engine rejects negative rates (deflation not supported)
    case("interest-neg", "G", [(GP + ("interest_rate_percent",), -3)], EITHER),
    case("discount-100", "L", [(GP + ("discount_rate_percent",), 100)], OK),
    case("discount-500", "G", [(GP + ("discount_rate_percent",), 500)], OK),
    case("inflation-100", "G", [(GP + ("inflation_rate_percent",), 100)], EITHER),
    case("interest-250", "L", [(GP + ("interest_rate_percent",), 250)], OK),
    case("discount-tiny", "G", [(GP + ("discount_rate_percent",), 1e-12)], OK),
    case("discount-huge-1e308", "G", [(GP + ("discount_rate_percent",), 1e308)], EITHER),
    case("investment_ratio-0", "L", [(GP + ("investment_ratio",), 0)], OK),
    case("investment_ratio-1", "G", [(GP + ("investment_ratio",), 1)], OK),
    case("investment_ratio-neg", "L", [(GP + ("investment_ratio",), -0.1)], RAISE),
    case("investment_ratio-1.5", "G", [(GP + ("investment_ratio",), 1.5)], RAISE),
    case("investment_ratio-50-as-percent", "L", [(GP + ("investment_ratio",), 50)], RAISE),
]


@pytest.mark.parametrize("base,muts,expect,kw", GP_VALUES)
def test_general_param_values(base, muts, expect, kw):
    check(expect, build(base, muts), **kw)


# ---------------------------------------------------------------------------
# 4. Timeline / overlap stress
# ---------------------------------------------------------------------------

def gp(**kv):
    return [(GP + (k,), v) for k, v in kv.items()]


def every_year(base):
    return [(RI + ("interval_in_years",), 1), (RM + ("interval_in_years",), 1),
            (MI + (REHAB,), 1), (MR + (REHAB,), 1), (BJ + ("interval_in_years",), 1),
            (EJ + ("interval_in_years",), 1)]


TIMELINE = [
    case("L-service_eq_analysis", "L", gp(service_life_years=150, analysis_period_years=150), OK),
    case("G-service_eq_analysis", "G", gp(service_life_years=150, analysis_period_years=150), OK),
    case("L-service_gt_analysis", "L", gp(service_life_years=200, analysis_period_years=150), OK),
    case("G-analysis_not_multiple", "G", gp(service_life_years=40, analysis_period_years=150), OK),
    case("L-analysis_not_multiple-7-of-50", "L", gp(service_life_years=7, analysis_period_years=50), OK),
    case("G-service1-construction12", "G", gp(service_life_years=1, analysis_period_years=10,
                                              construction_period_months=12), OK),
    case("L-service1-construction12", "L", gp(service_life_years=1, analysis_period_years=10,
                                              construction_period_months=12), OK),
    case("G-service1-construction18", "G", gp(service_life_years=1, analysis_period_years=10,
                                              construction_period_months=18), OK),
    case("L-service1-construction18", "L", gp(service_life_years=1, analysis_period_years=10,
                                              construction_period_months=18), OK),
    case("G-construction_eq_service_life", "G", gp(service_life_years=10, analysis_period_years=60,
                                                   construction_period_months=120), OK),
    case("G-construction_gt_service_life", "G", gp(service_life_years=10, analysis_period_years=60,
                                                   construction_period_months=150), OK),
    # ASSUMPTION: construction lasting the entire analysis period is degenerate: either reject or stay sane
    case("G-construction_eq_analysis", "G", gp(construction_period_months=150 * 12), EITHER),
    # ASSUMPTION: construction longer than the analysis period is invalid
    case("G-construction_gt_analysis", "G", gp(construction_period_months=151 * 12), RAISE),
    case("L-analysis1-construction18", "L", gp(analysis_period_years=1, construction_period_months=18,
                                               service_life_years=1), RAISE),
    case("G-analysis_period_1", "G", gp(analysis_period_years=1, service_life_years=1,
                                        construction_period_months=1), OK),
    case("G-construction-fractional-0.1-month", "G", gp(construction_period_months=0.1), OK),
    case("G-construction-1e-12", "G", gp(construction_period_months=1e-12), EITHER),
    case("G-service_life-fractional-10.5", "G", gp(service_life_years=10.5, analysis_period_years=50), OK),
    case("G-analysis-fractional-50.5", "G", gp(service_life_years=10, analysis_period_years=50.5), OK),
    case("G-service_life-0.5", "G", gp(service_life_years=0.5, analysis_period_years=5,
                                       construction_period_months=1), EITHER),
    case("G-long-analysis-1000y", "G", gp(service_life_years=30, analysis_period_years=1000), OK),
    case("G-service-life-huge-1e308", "G", gp(service_life_years=1e308), EITHER),
    case("G-analysis-huge-1e9", "G", gp(analysis_period_years=1e9), EITHER),
    case("L-everything-every-year", "L", every_year("L"), OK),
    case("G-everything-every-year-service5", "G", every_year("G") + gp(service_life_years=5, analysis_period_years=30), OK),
    # repair / bearing durations longer than intervals
    case("G-repair_duration_gt_interval", "G", [(MR + (REHAB,), 2), (MR + ("duration_in_months",), 36)], OK),
    case("L-repair_duration_gt_interval", "L", [(MR + (REHAB,), 1), (MR + ("duration_in_months",), 18)], OK),
    case("G-repair_duration_gt_service_life", "G", [(MR + ("duration_in_months",), 1200)], OK),
    case("G-bearing_duration_gt_interval", "G", [(BJ + ("interval_in_years",), 1),
                                                 (BJ + ("duration_in_days",), 500)], OK),
    case("L-bearing_duration_gt_interval", "L", [(BJ + ("interval_in_years",), 1),
                                                 (BJ + ("duration_in_days",), 400)], OK),
    case("G-demolition_gt_service_life", "G", gp(service_life_years=10, analysis_period_years=60) +
         [(EOL + ("duration_in_months",), 200)], OK),
    case("G-demolition_plus_construction_gt_service", "G",
         gp(service_life_years=10, analysis_period_years=60, construction_period_months=80) +
         [(EOL + ("duration_in_months",), 60)], OK),
    case("L-demolition_plus_construction_gt_service", "L",
         gp(service_life_years=5, analysis_period_years=40, construction_period_months=48) +
         [(EOL + ("duration_in_months",), 24)], OK),
    case("G-demolition-duration-0", "G", [(EOL + ("duration_in_months",), 0)], OK),  # 0 allowed, as construction
    case("G-repair-duration-0", "G", [(MR + ("duration_in_months",), 0)], RAISE),  # durations must be > 0
    case("G-joint-duration-0", "G", [(EJ + ("duration_in_days",), 0)], RAISE),
    case("G-bearing-duration-0", "G", [(BJ + ("duration_in_days",), 0)], RAISE),  # durations must be > 0
    case("G-repair-duration-neg", "G", [(MR + ("duration_in_months",), -3)], RAISE),
    case("G-bearing-duration-neg", "G", [(BJ + ("duration_in_days",), -2)], RAISE),
    case("G-demolition-duration-neg", "G", [(EOL + ("duration_in_months",), -1)], RAISE),
    case("G-repair-duration-nan", "G", [(MR + ("duration_in_months",), NAN)], RAISE),
    case("G-bearing-duration-inf", "G", [(BJ + ("duration_in_days",), INF)], RAISE),
    case("G-demolition-duration-str", "G", [(EOL + ("duration_in_months",), "1")], RAISE),
]

INTERVAL_PATHS = {
    "routine_inspection": RI + ("interval_in_years",),
    "routine_maintenance": RM + ("interval_in_years",),
    "major_inspection": MI + (REHAB,),
    "major_repair": MR + (REHAB,),
    "bearing": BJ + ("interval_in_years",),
    "expansion_joint": EJ + ("interval_in_years",),
}
INTERVAL_VALUES = [
    ("0", 0, RAISE), ("neg", -5, RAISE), ("nan", NAN, RAISE), ("inf", INF, RAISE), ("str", "5", RAISE),
    ("None", None, RAISE),
    ("1", 1, OK), ("0.5", 0.5, OK), ("0.3333", 0.3333, OK), ("1e-12", 1e-12, EITHER),
    ("eq_service_life", "SL", OK), ("gt_service_life", "SL+7", OK), ("gt_analysis", 1000, OK),
]

for name, path in INTERVAL_PATHS.items():
    for vid, val, exp in INTERVAL_VALUES:
        if val == "SL":
            val = Input_global["general_parameters"]["service_life_years"]
        elif val == "SL+7":
            val = Input_global["general_parameters"]["service_life_years"] + 7
        TIMELINE.append(case(f"G-interval-{name}-{vid}", "G", [(path, val)], exp))


@pytest.mark.parametrize("base,muts,expect,kw", TIMELINE)
def test_timeline(base, muts, expect, kw):
    check(expect, build(base, muts), **kw)


def test_timeline_events_inside_analysis_when_service_short():
    # with a short service life there must be reconstruction-related entries, all within [0, AP]
    inp = build("G", gp(service_life_years=10, analysis_period_years=35))
    res = assert_sane(call(inp), inp)
    years = sorted(float(k) for k in res["cash_flow"]["years"])
    assert years[0] == 0 and years[-1] <= 35 + 1e-6


def test_timeline_fractional_interval_years_unique_and_ordered_parseable():
    # all cash-flow keys parse as numbers and are unique after parsing
    inp = build("G", [(RI + ("interval_in_years",), 0.3333)])
    res = assert_sane(call(inp), inp)
    ys = [round(float(k), 6) for k in res["cash_flow"]["years"]]
    assert len(ys) == len(set(ys)), "duplicate cash_flow years after parsing"


# ---------------------------------------------------------------------------
# 5. Maintenance amounts (costs in currency, carbon in kgCO2e)
# ---------------------------------------------------------------------------

AMOUNT_KEYS = {"cost_per_inspection", "cost_per_maintenance", "kgCO2e_per_maintenance", "cost_per_repair",
               "kgCO2e_per_repair", "cost_per_replacement", "cost_per_demolition", "kgCO2e_per_demolition"}
AMOUNT_LEAVES = [p for p in MAINT_LEAVES if p[-1] in AMOUNT_KEYS]

# the removed percentage field next to each amount, as (block path, old key)
OLD_PCT = [
    (RI, "percentage_of_initial_construction_cost_per_year"),
    (RM, "percentage_of_initial_construction_cost_per_year"),
    (RM, "percentage_of_initial_carbon_emission_cost"),
    (MI, "percentage_of_initial_construction_cost"),
    (MR, "percentage_of_initial_construction_cost"),
    (MR, "percentage_of_initial_carbon_emission_cost"),
    (BJ, "percentage_of_super_structure_cost"),
    (EOL, "percentage_of_initial_construction_cost"),
    (EOL, "percentage_of_initial_carbon_emission_cost"),
]


def test_all_ten_amounts_present():
    assert len(AMOUNT_LEAVES) == 10


@pytest.mark.parametrize("val,exp", [(-1, RAISE), (0, OK), (1e9, OK), ("10", RAISE), (NAN, RAISE), (None, RAISE)],
                         ids=["neg", "zero", "huge", "str", "nan", "None"])
@pytest.mark.parametrize("path", AMOUNT_LEAVES, ids=["/".join(p[2:]) for p in AMOUNT_LEAVES])
def test_maintenance_amounts(path, val, exp):
    check(exp, build("G", [(path, val)]))


@pytest.mark.parametrize("block,old", OLD_PCT, ids=["/".join(b[2:]) + "/" + o for b, o in OLD_PCT])
def test_removed_percentage_field_rejected(block, old):
    check(RAISE, build("G", [(block + (old,), 50)]))


def test_amounts_used_when_construction_cost_is_zero():
    # the reason for the change: maintenance no longer depends on initial construction cost
    # the example has 0 demolition cost, so give it one to see end of life priced on its own
    res = call(build("G", [(EOL + ("cost_per_demolition",), 1000)]), cc=ic_with(cost=0, emissions_in_kgCO2e=0))
    use = res["use_stage"]
    assert use["economic"]["routine_inspection_costs"] > 0
    assert use["economic"]["periodic_maintenance"] > 0
    assert use["environmental"]["periodic_carbon_costs"] > 0
    eol = res["end_of_life"]
    assert any(v > 0 for v in walk_values(eol))


def walk_values(obj):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from walk_values(v)
    elif _is_num(obj):
        yield obj


def test_carbon_amount_converted_with_scc():
    # 1000 kg = 1 tonne -> cost = SCC (project currency), before present-worth factors
    from three_ps_lcca_core.core.stage_cost_v2.costs import activity_costs
    scc = build("G")["general_parameters"]["social_cost_of_carbon_per_tco2e"]
    # 1000 kg, one event (SPWF 1), no closure
    assert activity_costs(0, 1000, 0, 1, scc / 1000, 0, 0)["carbon_cost"] == pytest.approx(scc)


# ---------------------------------------------------------------------------
# 6. Traffic (non-global)
# ---------------------------------------------------------------------------

VEH = list(Input["traffic_and_road_data"]["vehicle_data"])
MINOR = Input["traffic_and_road_data"]["accident_severity_distribution"]["minor_percent"]


def all_traffic_zero():
    return [(VD + (v, "vehicles_per_day"), 0) for v in VEH]


def peak(vals):
    return [(AI + ("peak_hour_traffic_fraction_per_hour",), vals)]


TRAFFIC = [
    case("adt-all-zero", "L", all_traffic_zero(), OK),
    # ADT gate: with no traffic the road and accident blocks can be left out
    case("adt-zero-blocks-omitted", "L", all_traffic_zero() + [(AI, DEL), (SEV, DEL)], OK),
    case("adt-zero-road-omitted", "L", all_traffic_zero() + [(AI, DEL)], OK),
    case("adt-positive-road-omitted", "L", [(AI, DEL)], RAISE),
    case("adt-one-zero", "L", [(VD + ("small_cars", "vehicles_per_day"), 0)], OK),
    case("adt-float", "L", [(VD + ("small_cars", "vehicles_per_day"), 7271.5)], OK),
    case("adt-huge", "L", [(VD + ("small_cars", "vehicles_per_day"), 1e9)], EITHER),
    case("adt-negative", "L", [(VD + ("big_cars", "vehicles_per_day"), -10)], RAISE),
    case("adt-string", "L", [(VD + ("big_cars", "vehicles_per_day"), "7269")], RAISE),
    case("adt-None", "L", [(VD + ("big_cars", "vehicles_per_day"), None)], RAISE),
    case("adt-nan", "L", [(VD + ("big_cars", "vehicles_per_day"), NAN)], RAISE),
    case("adt-bool", "L", [(VD + ("big_cars", "vehicles_per_day"), True)], RAISE),
    case("emission-negative", "L", [(VD + ("lcv", "kgCO2e_per_km"), -0.3)], RAISE),
    case("emission-zero-all", "L", [(VD + (v, "kgCO2e_per_km"), 0) for v in VEH], OK),
    case("power_weight_ratio-zero", "L", [(VD + ("hcv", "power_weight_ratio"), 0)], RAISE),
    case("power_weight_ratio-negative", "L", [(VD + ("mcv", "power_weight_ratio"), -8)], RAISE),
    case("power_weight_ratio-string", "L", [(VD + ("hcv", "power_weight_ratio"), "7.22")], RAISE),
    # accident distribution
    case("accident-sum-not-100", "L", [(VD + ("small_cars", "accident_share_percent"), 50)], RAISE),
    case("accident-all-zero", "L", [(VD + (v, "accident_share_percent"), 0) for v in VEH], RAISE),
    case("accident-negative", "L", [(VD + ("small_cars", "accident_share_percent"), -12.18),
                                    (VD + ("two_wheelers", "accident_share_percent"), 74.61 + 24.36)], RAISE),
    case("accident-one-vehicle-100", "L", [(VD + (v, "accident_share_percent"), 0) for v in VEH] +
         [(VD + ("small_cars", "accident_share_percent"), 100)], OK),
    case("accident-as-fraction", "L", [(VD + (v, "accident_share_percent"),
                                        Input["traffic_and_road_data"]["vehicle_data"][v]["accident_share_percent"] / 100)
                                       for v in VEH], RAISE),
    case("accident-on-zero-traffic-vehicle", "L", [(VD + ("mcv", "accident_share_percent"), 0.59),
                                                   (VD + ("hcv", "accident_share_percent"), 0)], EITHER),
    case("severity-sum-not-100", "L", [(SEV + ("minor_percent",), 50)], RAISE),
    case("severity-negative", "L", [(SEV + ("minor_percent",), -25.7), (SEV + ("major_percent",), 61.42 + 51.4)], RAISE),
    case("severity-missing-key", "L", [(SEV + ("minor_percent",), DEL)], RAISE),
    case("severity-extra-key", "L", [(SEV + ("catastrophic",), 0)], EITHER),
    case("severity-as-fraction", "L", [(SEV + ("minor_percent",), 0.257), (SEV + ("major_percent",), 0.6142),
                                       (SEV + ("fatal_percent",), 0.1288)], RAISE),
    case("severity-all-fatal", "L", [(SEV + ("minor_percent",), 0), (SEV + ("major_percent",), 0), (SEV + ("fatal_percent",), 100)], OK),
    # All 0 would make the human accident cost 0 without a message
    case("severity-all-zero", "L", [(SEV + ("minor_percent",), 0), (SEV + ("major_percent",), 0), (SEV + ("fatal_percent",), 0)], RAISE),
    # With no traffic the accident blocks are not checked, so all 0 is accepted
    case("severity-all-zero-adt-zero", "L", all_traffic_zero() + [(SEV + ("minor_percent",), 0), (SEV + ("major_percent",), 0), (SEV + ("fatal_percent",), 0)], OK),
    # Shared tolerance: the sum can be off by 0.1 at most
    case("severity-sum-99.95", "L", [(SEV + ("minor_percent",), MINOR - 0.05)], OK),
    case("severity-sum-99.8", "L", [(SEV + ("minor_percent",), MINOR - 0.2)], RAISE),
    # peak hour list
    case("peak-empty", "L", peak([]), EITHER),
    case("peak-25-entries", "L", peak([0.01] * 25), RAISE),
    case("peak-value-gt-1", "L", peak([1.5]), RAISE),
    case("peak-value-negative", "L", peak([-0.1, 0.1]), RAISE),
    case("peak-sum-gt-1", "L", peak([0.6, 0.6]), RAISE),
    case("peak-24-sum-1", "L", peak([1 / 24] * 24), OK),
    case("peak-24-sum-0.5", "L", peak([0.5 / 24] * 24), RAISE),
    case("peak-single-1.0", "L", peak([1.0]), OK),
    case("peak-percent-not-fraction", "L", peak([10, 10]), RAISE),
    case("peak-string", "L", peak("0.1,0.1"), RAISE),
    case("peak-None", "L", peak(None), RAISE),
    case("peak-scalar", "L", peak(0.1), RAISE),
    case("peak-list-of-str", "L", peak(["0.1", "0.1"]), RAISE),
    case("peak-nan", "L", peak([NAN]), RAISE),
    # vehicles
    case("vehicle-unknown-tractor", "L", [(VD + ("tractor",), {"vehicles_per_day": 10,
                                                               "kgCO2e_per_km": 0.5,
                                                               "accident_share_percent": 0})], RAISE),
    # ASSUMPTION: a missing vehicle class with zero traffic and zero accidents is equivalent to absent
    case("vehicle-missing-mcv", "L", [(VD + ("mcv",), DEL)], RAISE),  # every vehicle type is required
    case("vehicle-missing-small_cars", "L", [(VD + ("small_cars",), DEL)], RAISE),
    case("vehicle-data-empty", "L", [(VD, {})], RAISE),  # all 8 vehicle types are required, also with no traffic
    case("vehicle-entry-None", "L", [(VD + ("lcv",), None)], RAISE),
    # additional inputs
    case("carriageway-unknown-9L", "L", [(AI + ("alternate_road_lane_type",), "9L")], RAISE),
    case("carriageway-lowercase-2l", "L", [(AI + ("alternate_road_lane_type",), "2l")], RAISE),
    case("carriageway-None", "L", [(AI + ("alternate_road_lane_type",), None)], RAISE),
    case("carriageway-int-2", "L", [(AI + ("alternate_road_lane_type",), 2)], RAISE),
    case("carriage-width-0", "L", [(AI + ("carriage_width_in_m",), 0)], RAISE),
    case("carriage-width-neg", "L", [(AI + ("carriage_width_in_m",), -8)], RAISE),
    case("roughness-neg", "L", [(AI + ("road_roughness_mm_per_km",), -2000)], RAISE),
    case("roughness-0", "L", [(AI + ("road_roughness_mm_per_km",), 0)], EITHER),
    case("rise-fall-huge", "L", [(AI + ("road_rise_m_per_km",), 1e6), (AI + ("road_fall_m_per_km",), 1e6)], EITHER),
    case("rise-neg", "L", [(AI + ("road_rise_m_per_km",), -5)], RAISE),
    case("reroute-0", "L", [(AI + ("additional_reroute_distance_km",), 0)], OK),
    case("reroute-neg", "L", [(AI + ("additional_reroute_distance_km",), -1)], RAISE),
    case("travel-time-neg", "L", [(AI + ("additional_travel_time_min",), -0.5)], RAISE),
    case("reroute-and-time-0", "L", [(AI + ("additional_reroute_distance_km",), 0),
                                     (AI + ("additional_travel_time_min",), 0)], OK),
    case("crash-rate-neg", "L", [(AI + ("crash_rate_accidents_per_million_road_km_per_day",), -1)], RAISE),
    case("crash-rate-0", "L", [(AI + ("crash_rate_accidents_per_million_road_km_per_day",), 0)], OK),
    case("work-zone-mult-0", "L", [(AI + ("work_zone_multiplier",), 0)], EITHER),
    case("work-zone-mult-neg", "L", [(AI + ("work_zone_multiplier",), -1)], RAISE),
    case("work-zone-mult-nan", "L", [(AI + ("work_zone_multiplier",), float("nan"))], RAISE),
    case("work-zone-mult-above-1", "L", [(AI + ("work_zone_multiplier",), 1.5)], OK),
    case("work-zone-mult-above-3", "L", [(AI + ("work_zone_multiplier",), 10)], OK),
    case("hourly-capacity-0", "L", [(AI + ("hourly_capacity",), 0)], RAISE),
    case("hourly-capacity-neg", "L", [(AI + ("hourly_capacity",), -1900)], RAISE),
    case("hourly-capacity-tiny", "L", [(AI + ("hourly_capacity",), 1e-12)], EITHER),
    case("force-free-flow-False", "L", [(AI + ("force_free_flow_off_peak",), False)], OK),
    case("force-free-flow-str-yes", "L", [(AI + ("force_free_flow_off_peak",), "yes")], RAISE),
    case("force-free-flow-int-1", "L", [(AI + ("force_free_flow_off_peak",), 1)], RAISE),
    case("force-free-flow-None", "L", [(AI + ("force_free_flow_off_peak",), None)], RAISE),
    # wpi
    case("wpi-None", "L", [], RAISE, wpi=None),  # non-global mode requires wpi
    case("wpi-empty-dict", "L", [], RAISE, wpi={}),
    case("wpi-missing-vehicle-hcv", "L", [], RAISE,
         wpi={"year": 2024, "WPI": {k: v for k, v in WPI["WPI"].items() if k != "hcv"}}),
    case("wpi-missing-field-petrol", "L", [], RAISE,
         wpi={"year": 2024, "WPI": {k: ({kk: vv for kk, vv in v.items() if kk != "petrol"} if k == "small_cars" else v)
                                    for k, v in WPI["WPI"].items()}}),
    case("wpi-negative-factor", "L", [], RAISE,
         wpi={"year": 2024, "WPI": {k: ({**v, "diesel": -1.7} if k == "lcv" else v) for k, v in WPI["WPI"].items()}}),
    case("wpi-string-factor", "L", [], RAISE,
         wpi={"year": 2024, "WPI": {k: ({**v, "diesel": "1.7"} if k == "lcv" else v) for k, v in WPI["WPI"].items()}}),
    case("wpi-nan-factor", "L", [], RAISE,
         wpi={"year": 2024, "WPI": {k: ({**v, "vot_cost": NAN} if k == "lcv" else v) for k, v in WPI["WPI"].items()}}),
    case("wpi-not-a-dict", "L", [], RAISE, wpi="2024"),
    case("wpi-extra-vehicle", "L", [], RAISE,  # an unknown key is rejected, as in every block
         wpi={"year": 2024, "WPI": {**WPI["WPI"], "tractor": WPI["WPI"]["hcv"]}}),
]


@pytest.mark.parametrize("base,muts,expect,kw", TRAFFIC)
def test_traffic(base, muts, expect, kw):
    check(expect, build(base, muts), **kw)


# ---------------------------------------------------------------------------
# 7. Global mode / mode mixing
# ---------------------------------------------------------------------------

MODE = [
    # ASSUMPTION: an unused traffic block in global mode is ignored
    case("G-with-traffic-block", "G", [(TR, copy.deepcopy(Input["traffic_and_road_data"]))], OK),
    case("L-with-daily-ruc-block", "L", [(RUC, copy.deepcopy(Input_global[RUC[0]]))], OK),
    case("L-flag-true-no-ruc-block", "L", [(GP + ("use_global_road_user_calculations",), True)], RAISE),
    case("G-flag-false-no-traffic", "G", [(GP + ("use_global_road_user_calculations",), False)], RAISE),
    case("G-ruc-zero", "G", [(RUC + ("total_daily_ruc",), 0)], OK),
    case("G-ruc-negative", "G", [(RUC + ("total_daily_ruc",), -128618.886)], RAISE),
    case("G-ruc-string", "G", [(RUC + ("total_daily_ruc",), "128618.886")], RAISE),
    case("G-ruc-None", "G", [(RUC + ("total_daily_ruc",), None)], RAISE),
    case("G-ruc-nan", "G", [(RUC + ("total_daily_ruc",), NAN)], RAISE),
    case("G-ruc-inf", "G", [(RUC + ("total_daily_ruc",), INF)], RAISE),
    case("G-ruc-tiny", "G", [(RUC + ("total_daily_ruc",), 1e-12)], OK),
    case("G-emission-negative", "G", [(RUC + ("total_carbon_emission", "total_emission_kgCO2e"), -772.2)], RAISE),
    case("G-emission-zero", "G", [(RUC + ("total_carbon_emission", "total_emission_kgCO2e"), 0)], OK),
    case("G-emission-string", "G", [(RUC + ("total_carbon_emission", "total_emission_kgCO2e"), "772")], RAISE),
    case("G-emission-block-is-number", "G", [(RUC + ("total_carbon_emission",), 772.2)], RAISE),
    case("G-ruc-block-None", "G", [(RUC, None)], RAISE),
    case("G-ruc-block-empty", "G", [(RUC, {})], RAISE),
    case("G-wpi-None", "G", [], OK, wpi=None),
    case("G-wpi-garbage-ignored-or-rejected", "G", [], EITHER, wpi={"junk": 1}),
]


@pytest.mark.parametrize("base,muts,expect,kw", MODE)
def test_mode(base, muts, expect, kw):
    check(expect, build(base, muts), **kw)


# ---------------------------------------------------------------------------
# 8. Construction costs
# ---------------------------------------------------------------------------

def cc_with(**kv):
    d = copy.deepcopy(CC)
    for k, v in kv.items():
        if v is DEL:
            del d[k]
        else:
            d[k] = v
    return d


def ic_with(**kv):
    """CC with keys of the initial_construction block changed (DEL removes one)."""
    d = copy.deepcopy(CC)
    for k, v in kv.items():
        if v is DEL:
            del d["initial_construction"][k]
        else:
            d["initial_construction"][k] = v
    return d


IC = CC["initial_construction"]
ALL_ZERO = {"initial_construction": {"cost": 0, "emissions_in_kgCO2e": 0}, "total_scrap_value_after_demolition": 0}

COSTS = [
    # ASSUMPTION: a zero-cost structure is degenerate but computable
    case("cc-all-zero", "G", [], OK, cc=ALL_ZERO),
    case("cc-initial-zero", "L", [], OK, cc=ic_with(cost=0)),
    case("cc-initial-negative", "G", [], RAISE, cc=ic_with(cost=-1)),
    case("cc-carbon-zero", "L", [], OK, cc=ic_with(emissions_in_kgCO2e=0)),
    case("cc-carbon-negative", "G", [], RAISE, cc=ic_with(emissions_in_kgCO2e=-5)),
    case("cc-carbon-nan", "G", [], RAISE, cc=ic_with(emissions_in_kgCO2e=NAN)),
    case("cc-initial-block-missing", "G", [], RAISE, cc=cc_with(initial_construction=DEL)),
    case("cc-initial-block-None", "L", [], RAISE, cc=cc_with(initial_construction=None)),
    case("cc-initial-block-number", "G", [], RAISE, cc=cc_with(initial_construction=12843979.44)),
    case("cc-initial-block-extra-key", "G", [], RAISE, cc=ic_with(cost_per_m2=5)),
    # the old flat keys are not accepted inside the section
    case("cc-old-flat-cost-key", "G", [], RAISE, cc=cc_with(initial_construction_cost=12843979.44)),
    case("cc-old-scrap-key", "L", [], RAISE,
         cc=cc_with(total_scrap_value_after_demolition=DEL, total_scrap_value=2164095.02)),
    # the scrap value is a credit and is always entered as >= 0
    case("cc-scrap-negative", "G", [], RAISE, cc=cc_with(total_scrap_value_after_demolition=-2164095.02)),
    case("cc-scrap-zero", "L", [], OK, cc=cc_with(total_scrap_value_after_demolition=0)),
    case("cc-scrap-gt-initial", "G", [], EITHER, cc=cc_with(total_scrap_value_after_demolition=1e9)),
    case("cc-empty", "G", [], RAISE, cc={}),
    case("cc-None", "G", [], RAISE, cc=None),
    case("cc-list", "G", [], RAISE, cc=[1, 2, 3, 4]),
    # unknown keys are rejected, as in every other input section
    case("cc-extra-key", "G", [], RAISE, cc=cc_with(contingency=1000)),
    case("cc-section-missing-L", "L", [], RAISE, cc=DEL),
    case("cc-section-missing-G", "G", [], RAISE, cc=DEL),
    case("cc-scrap-None", "G", [], RAISE, cc=cc_with(total_scrap_value_after_demolition=None)),
    case("cc-initial-str", "G", [], RAISE, cc=ic_with(cost="12843979.44")),
    case("cc-initial-None", "L", [], RAISE, cc=ic_with(cost=None)),
    case("cc-initial-nan", "G", [], RAISE, cc=ic_with(cost=NAN)),
    case("cc-initial-inf", "G", [], RAISE, cc=ic_with(cost=INF)),
    case("cc-initial-bool", "G", [], RAISE, cc=ic_with(cost=True)),
    case("cc-tiny", "G", [], OK, cc={"initial_construction": {k: 1e-12 for k in IC}, "total_scrap_value_after_demolition": 1e-12}),
    case("cc-int-values", "L", [], OK, cc={"initial_construction": {k: int(v) for k, v in IC.items()},
                                           "total_scrap_value_after_demolition": int(CC["total_scrap_value_after_demolition"])}),
    case("cc-missing-total_scrap_value_after_demolition", "G", [], RAISE, cc=cc_with(total_scrap_value_after_demolition=DEL)),
    case("cc-str-total_scrap_value_after_demolition", "L", [], RAISE, cc=cc_with(total_scrap_value_after_demolition=str(CC["total_scrap_value_after_demolition"]))),
] + [
    case(f"cc-missing-initial-{k}", "G", [], RAISE, cc=ic_with(**{k: DEL})) for k in IC
] + [
    case(f"cc-str-initial-{k}", "L", [], RAISE, cc=ic_with(**{k: str(IC[k])})) for k in IC
]


@pytest.mark.parametrize("base,muts,expect,kw", COSTS)
def test_construction_costs(base, muts, expect, kw):
    check(expect, build(base, muts), **kw)


@pytest.mark.parametrize("old_key,val", [("superstructure_construction_cost", 9356038.92),
                                         ("initial_carbon_emissions_cost", 2065434.91)])
def test_removed_construction_fields_rejected(old_key, val):
    check(RAISE, build("G"), cc=cc_with(**{old_key: val}))


def test_input_not_modified():
    inp = build("G")
    before = copy.deepcopy(inp)
    call(inp)
    assert inp == before


def test_initial_carbon_priced_with_scc():
    inp = build("G")
    scc = inp["general_parameters"]["social_cost_of_carbon_per_tco2e"]
    res = call(inp)
    assert res["initial_stage"]["environmental"]["initial_material_carbon_emission_cost"] == pytest.approx(
        IC["emissions_in_kgCO2e"] / 1000 * scc)


# ---------------------------------------------------------------------------
# 9. Debug mode (written into a temp cwd)
# ---------------------------------------------------------------------------

DEBUG = [
    case("debug-L-baseline", "L", [], OK),
    case("debug-G-baseline", "G", [], OK),
    case("debug-G-service1-construction18", "G", gp(service_life_years=1, analysis_period_years=10,
                                                    construction_period_months=18), OK),
    case("debug-L-everything-every-year", "L", every_year("L"), OK),
    case("debug-G-invalid-interval-0", "G", [(MR + (REHAB,), 0)], RAISE),
    case("debug-L-missing-traffic", "L", [(TR, DEL)], RAISE),
]


@pytest.mark.parametrize("base,muts,expect,kw", DEBUG)
def test_debug_mode(base, muts, expect, kw, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    check(expect, build(base, muts), debug=True, **kw)


def test_metadata_input_with_zero_traffic():
    """InputMetaData keeps no traffic block when all counts are 0: it must give the same result as the dict."""
    from three_ps_lcca_core.inputs.input import InputMetaData

    data = copy.deepcopy(Input)
    for vehicle in data["traffic_and_road_data"]["vehicle_data"].values():
        vehicle["vehicles_per_day"] = 0
    metadata = InputMetaData.from_dict(data)
    assert metadata.traffic_and_road_data is None

    from_metadata = run_full_lcc_analysis(metadata, wpi=WPI, report=False)
    from_dict = run_full_lcc_analysis(data, wpi=WPI, report=False)
    assert from_metadata == from_dict


@pytest.mark.parametrize("value", [None, 0.1, "0.1,0.1", (0.1, 0.1), {"h1": 0.1}])
def test_peak_hours_not_a_list_gives_a_clear_error(value):
    # Without this check, None and 0.1 gave a raw "object is not iterable" error
    from three_ps_lcca_core.inputs.input import AdditionalInputs

    road = copy.deepcopy(Input["traffic_and_road_data"]["road_and_detour"])
    road["peak_hour_traffic_fraction_per_hour"] = value
    with pytest.raises(TypeError, match=r"must be a list of numbers.*Use \[\] for no peak hours"):
        AdditionalInputs(**road)


def test_detailed_metadata_with_global_flag_is_rejected():
    # Before: it ran the detailed cost while the results said the traffic data was ignored
    from three_ps_lcca_core.inputs.input import InputMetaData

    data = copy.deepcopy(Input)
    data["general_parameters"]["use_global_road_user_calculations"] = True
    with pytest.raises(ValueError, match="Use InputGlobalMetaData for global mode"):
        InputMetaData.from_dict(data)


def test_global_flag_without_global_block_gives_a_clear_error():
    # Before: a raw KeyError
    data = copy.deepcopy(Input)
    data["general_parameters"]["use_global_road_user_calculations"] = True
    with pytest.raises(ValueError, match="requires the 'daily_road_user_cost_with_vehicular_emissions' block"):
        run_full_lcc_analysis(data, wpi=WPI, report=False)


@pytest.mark.parametrize("mode,path", [
    ("G", ("daily_road_user_cost_with_vehicular_emissions", "total_carbon_emission")),
    ("G", ("daily_road_user_cost_with_vehicular_emissions", "total_daily_ruc")),
    ("G", ("construction_costs",)),
    ("L", ("construction_costs",)),
    ("L", ("maintenance_and_stage_parameters",)),
])
def test_missing_key_gives_a_clear_error(mode, path):
    # Before: a raw KeyError
    data = copy.deepcopy(Input_global if mode == "G" else Input)
    block = data
    for key in path[:-1]:
        block = block[key]
    del block[path[-1]]
    with pytest.raises(ValueError, match=f"Missing the required key '{'.'.join(path)}'"):
        run_full_lcc_analysis(data, wpi=WPI, report=False)


@pytest.mark.parametrize("year", [True, "2024", 0, -1, NAN, 2024.5, None, "missing"])
def test_bad_wpi_year_gives_a_warning_not_an_error(year):
    # year is metadata: the calculation does not read it
    wpi = copy.deepcopy(WPI)
    if year == "missing":
        del wpi["year"]
    else:
        wpi["year"] = year
    with pytest.warns(UserWarning, match="WPI year is metadata"):
        results = run_full_lcc_analysis(copy.deepcopy(Input), wpi=wpi, report=False)
    assert any("WPI year is metadata" in message for message in results["warnings"])
    assert results == {**run_full_lcc_analysis(copy.deepcopy(Input), wpi=WPI, report=False), "warnings": results["warnings"]}


def test_good_wpi_year_gives_no_year_warning():
    results = run_full_lcc_analysis(copy.deepcopy(Input), wpi=WPI, report=False)
    assert not any("WPI year" in message for message in results["warnings"])


def test_missing_field_inside_a_block_gives_a_clear_error():
    # Before: Python's "missing 1 required positional argument: 'cost'"
    data = copy.deepcopy(Input)
    del data["construction_costs"]["initial_construction"]["cost"]
    with pytest.raises(ValueError, match="Missing the required key 'construction_costs.initial_construction.cost'"):
        run_full_lcc_analysis(data, wpi=WPI, report=False)


@pytest.mark.parametrize("key", ["initial_construction", "replacement_of_bearings"])
def test_block_that_is_not_a_dict_gives_a_clear_error(key):
    # Before: "Value after ** must be a mapping, not int"
    data = copy.deepcopy(Input)
    if key == "initial_construction":
        data["construction_costs"][key] = 5
    else:
        data["maintenance_and_stage_parameters"]["stage_costs"][key] = 5
    with pytest.raises(TypeError, match=rf"\.{key}' must be a dict of values, got 5"):
        run_full_lcc_analysis(data, wpi=WPI, report=False)


def test_debug_dir_puts_the_debug_files_in_that_folder(tmp_path, monkeypatch):
    # Before: the files always went to ./debug and ./report of the current folder
    run_folder = tmp_path / "run"
    target_folder = tmp_path / "out"
    run_folder.mkdir()
    monkeypatch.chdir(run_folder)
    run_full_lcc_analysis(copy.deepcopy(Input), wpi=WPI, debug=True, debug_dir=target_folder)
    assert list(run_folder.iterdir()) == []
    assert (target_folder / "debug" / "A0_Core_Inputs.json").is_file()
    assert (target_folder / "report" / "stage_cost_report.json").is_file()


def test_debug_dir_that_is_not_a_path_gives_a_clear_error():
    with pytest.raises(TypeError, match="debug_dir must be a folder path"):
        run_full_lcc_analysis(copy.deepcopy(Input), wpi=WPI, debug=True, debug_dir=5)


@pytest.mark.parametrize("stage_costs,message", [
    # A key at the wrong level: the error shows where it belongs
    ({"routine": {}, "inspection": {}}, "Missing the required key 'maintenance_and_stage_parameters.stage_costs.routine.inspection'"),
    # A list in place of a dict: before, Python's "list indices must be integers or slices, not str"
    ([], "'maintenance_and_stage_parameters.stage_costs' must be a dict of values, got"),
])
def test_nested_block_error_gives_the_full_path(stage_costs, message):
    data = copy.deepcopy(Input)
    data["maintenance_and_stage_parameters"]["stage_costs"] = stage_costs
    with pytest.raises((ValueError, TypeError), match=message):
        run_full_lcc_analysis(data, wpi=WPI, report=False)


def _zero_traffic_input():
    data = copy.deepcopy(Input)
    for vehicle in data["traffic_and_road_data"]["vehicle_data"].values():
        vehicle["vehicles_per_day"] = 0
    return data


@pytest.mark.parametrize("data_maker", [lambda: copy.deepcopy(Input_global), _zero_traffic_input])
def test_wpi_that_is_not_used_is_not_checked(data_maker):
    # Global mode and ADT = 0 do not use wpi, so a bad wpi must not stop the run
    bad_wpi = copy.deepcopy(WPI)
    bad_wpi["WPI"]["lcv"]["petrol"] = -1
    bad_wpi["WPI"]["unknown_vehicle"] = {}
    run_full_lcc_analysis(data_maker(), wpi=bad_wpi, report=False)


def test_wpi_that_is_used_is_checked():
    bad_wpi = copy.deepcopy(WPI)
    bad_wpi["WPI"]["lcv"]["petrol"] = -1
    with pytest.raises(ValueError, match="WPI.lcv: petrol must be > 0"):
        run_full_lcc_analysis(copy.deepcopy(Input), wpi=bad_wpi, report=False)


def test_rough_road_with_speed_below_0_fails_in_validation():
    # The IRC speed equations go below 0 on a very rough road: the validator stops the run
    inp = build("L", [(AI + ("road_roughness_mm_per_km",), 60000)])
    with pytest.raises(ValueError, match=r"Input validation failed:\n.*road_and_detour: speed for .* must be positive"):
        call(inp)
