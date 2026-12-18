from three_ps_lcca_core.constants import DAYS_IN_YEAR
from three_ps_lcca_core.inputs.input import validate_input
from three_ps_lcca_core.core.utils.clash_detector import dropped_events, durations_from_inputs, ACTIVITIES, BLOCKS

import copy
import math
import time

import pytest


# ---------------------------------------------------------------------------
# Helpers (activities and matrix come from clash_detector)
# ---------------------------------------------------------------------------

# Cost name -> activity. The cases below are written as timelines of cost names, the way
# the old engine called the detector; mark_clashes turns them into the events that
# dropped_events takes.
ACTIVITY_OF = {
    # Demolition (reconstruction and end of life)
    "demolition_cost": "demolition",
    "demolition_carbon_cost": "demolition",
    "demolition_vehicular_emission_cost": "demolition",
    "ruc_demolition": "demolition",
    "reuse_cost": "demolition",
    "reuse_carbon_cost": "demolition",
    "recycling_cost": "demolition",
    "recycling_carbon_cost": "demolition",
    "dumping_cost": "demolition",
    "dumping_carbon_cost": "demolition",
    # Construction (initial and reconstruction)
    "initial_construction_cost": "construction",
    "initial_material_carbon_emission_cost": "construction",
    "initial_vehicular_emission_cost": "construction",
    "initial_road_user_cost": "construction",
    "time_cost_of_loan": "construction",
    "cost_of_reconstruction_after_demolition": "construction",
    "carbon_cost_of_reconstruction_after_demolition": "construction",
    "reconstruction_vehicular_emission_cost": "construction",
    "ruc_reconstruction": "construction",
    # Major repair
    "major_repair_cost": "major_repair",
    "major_repair_material_carbon_emission_costs": "major_repair",
    "major_repair_vehicular_emission_costs": "major_repair",
    "major_repair_road_user_costs": "major_repair",
    # Bearing replacement
    "replacement_costs_for_bearings": "bearing_replacement",
    "vehicular_emission_costs_for_replacement_of_bearings": "bearing_replacement",
    "road_user_costs_for_replacement_of_bearings": "bearing_replacement",
    # Expansion joint replacement
    "replacement_costs_for_expansion_joints": "expansion_joint_replacement",
    "vehicular_emission_costs_for_replacement_of_expansion_joints": "expansion_joint_replacement",
    "road_user_costs_for_replacement_of_expansion_joints": "expansion_joint_replacement",
    # Periodic maintenance (routine maintenance)
    "periodic_maintenance": "periodic_maintenance",
    "periodic_carbon_costs": "periodic_maintenance",
    # Inspections
    "major_inspection_costs": "major_inspection",
    "routine_inspection_costs": "routine_inspection",
}


def mark_clashes(timeline, durations=None):
    """
    Copy of the timeline with every year marked: all original "components" are kept, plus
        "clash_detected": True if any of that year's components is dropped,
        "clashing_components": the components dropped (blocked by another activity),
        "recommended_components": the components that go ahead.
    The input is not changed. durations: activity -> years (missing = a point in time).
    """
    # One event per (year, activity)
    events = sorted({(float(year), ACTIVITY_OF[item])
                     for year, entry in timeline.items()
                     for item in entry.get("components", {}) if item in ACTIVITY_OF})
    dropped = {events[n] for n in dropped_events(events, durations)}

    marked = {}
    for year, entry in timeline.items():
        components = entry.get("components", {})
        out = [item for item in components if (float(year), ACTIVITY_OF.get(item)) in dropped]
        marked[year] = {
            **entry,
            "clash_detected": bool(out),
            "clashing_components": out,
            "recommended_components": [item for item in components if item not in out],
        }
    return marked


DEM = "demolition"
CON = "construction"
MR = "major_repair"
MI = "major_inspection"
BJ = "bearing_replacement"
EJ = "expansion_joint_replacement"
PM = "periodic_maintenance"
RI = "routine_inspection"

# One representative component per activity
C = {a: next(item for item, x in ACTIVITY_OF.items() if x == a) for a in ACTIVITIES}


def entry(*names, **extra):
    e = {"pwf": 1.0, "inflation_factor": 1.0, "components": {n: 1.0 for n in names}}
    e.update(extra)
    return e


def dropped(out, y):
    return out[y]["clashing_components"]


def kept(out, y):
    return out[y]["recommended_components"]


def assert_partition(out, timeline):
    for y, e in timeline.items():
        comps = list(e.get("components") or {})
        o = out[y]
        assert sorted(o["clashing_components"] + o["recommended_components"]) == sorted(comps)
        assert set(o["clashing_components"]).isdisjoint(o["recommended_components"])
        assert o["clash_detected"] is bool(o["clashing_components"])
        # each list follows the original order
        assert o["clashing_components"] == [c for c in comps if c in o["clashing_components"]]
        assert o["recommended_components"] == [c for c in comps if c in o["recommended_components"]]


# ---------------------------------------------------------------------------
# Constants: ACTIVITIES, BLOCKS, ACTIVITY_OF
# ---------------------------------------------------------------------------

def test_blocks_shape_8x8():
    # matrix must be square, one row/col per activity
    assert len(BLOCKS) == 8
    assert all(len(row) == 8 for row in BLOCKS)


def test_blocks_values_only_0_or_1():
    # matrix is boolean-ish
    assert all(v in (0, 1) for row in BLOCKS for v in row)


def test_activity_of_values_are_all_known_activities():
    # no component maps to an activity outside the matrix
    assert set(ACTIVITY_OF.values()) <= set(ACTIVITIES)


def test_every_activity_has_at_least_one_component():
    # every matrix row is reachable from some component
    assert set(ACTIVITY_OF.values()) == set(ACTIVITIES)


# ---------------------------------------------------------------------------
# Matrix behaviour: all 64 pairs
# ---------------------------------------------------------------------------

OFF_DIAG = [(a, b) for a in ACTIVITIES for b in ACTIVITIES if a != b]


@pytest.mark.parametrize("a,b", OFF_DIAG)
def test_pair_same_year_instants(a, b):
    # two instants in the same year overlap; lower-index activity is processed first and
    # the other one is dropped iff the first blocks it
    tl = {5: entry(C[a], C[b])}
    out = mark_clashes(tl)
    ia, ib = ACTIVITIES.index(a), ACTIVITIES.index(b)
    first, second = (a, b) if ia < ib else (b, a)
    fi, si = ACTIVITIES.index(first), ACTIVITIES.index(second)
    if BLOCKS[fi][si]:
        exp_drop = [C[second]]
    else:
        exp_drop = []
    assert dropped(out, 5) == exp_drop
    assert kept(out, 5) == [c for c in (C[a], C[b]) if c not in exp_drop]
    assert out[5]["clash_detected"] is bool(exp_drop)


@pytest.mark.parametrize("a", ACTIVITIES)
def test_pair_same_activity_overlapping_years(a):
    # same activity, two years, spans overlap (dur 2, 1 year apart): only CON blocks itself
    tl = {0: entry(C[a]), 1: entry(C[a])}
    out = mark_clashes(tl, {a: 2})
    i = ACTIVITIES.index(a)
    assert dropped(out, 0) == []
    if BLOCKS[i][i]:
        assert dropped(out, 1) == [C[a]]
    else:
        assert dropped(out, 1) == []


@pytest.mark.parametrize("a,b", OFF_DIAG)
def test_pair_far_apart_never_clash(a, b):
    # far-apart instants never overlap so nothing is dropped
    tl = {0: entry(C[a]), 100: entry(C[b])}
    out = mark_clashes(tl)
    assert dropped(out, 0) == [] and dropped(out, 100) == []
    assert out[0]["clash_detected"] is False and out[100]["clash_detected"] is False


# ---------------------------------------------------------------------------
# Overlap boundaries
# ---------------------------------------------------------------------------

def test_touching_both_positive_is_sequence_not_clash():
    # CON [0,2], MR [2,3]: touch only, both positive -> both kept
    out = mark_clashes({0: entry(C[CON]), 2: entry(C[MR])}, {CON: 2, MR: 1})
    assert dropped(out, 2) == []


def test_touching_before_start_both_positive_not_clash():
    # MR [-1,0] ends exactly when CON [0,2] starts -> sequence
    out = mark_clashes({-1: entry(C[MR]), 0: entry(C[CON])}, {CON: 2, MR: 1})
    assert dropped(out, -1) == []


def test_point_at_end_of_construction_is_kept():
    # CON [0,2) does not hold 2: RI at 2 (opening day) goes ahead; RI at 0 is inside -> dropped
    out = mark_clashes({0: entry(C[CON], C[RI]), 2: entry(C[RI])}, {CON: 2})
    assert dropped(out, 2) == []
    assert dropped(out, 0) == [C[RI]]


def test_instant_at_start_of_construction_clashes():
    # RI at construction start year (same entry) -> overlap
    out = mark_clashes({0: entry(C[CON], C[RI])}, {CON: 2})
    assert dropped(out, 0) == [C[RI]]
    assert kept(out, 0) == [C[CON]]


def test_instant_at_start_of_construction_separate_entry():
    # CON starting at 3, RI at 3.0 float key == same instant -> overlap
    out = mark_clashes({3: entry(C[CON]), 3.0001: entry(C[MI]), 2.9999: entry(C[RI])}, {CON: 1})
    assert dropped(out, 3.0001) == [C[MI]]  # inside span
    assert dropped(out, 2.9999) == []  # just before start


def test_instant_inside_span_clashes():
    # RI strictly inside CON span
    out = mark_clashes({0: entry(C[CON]), 1: entry(C[RI])}, {CON: 2})
    assert dropped(out, 1) == [C[RI]]


def test_instant_just_after_span_kept():
    # RI just after CON end -> no overlap
    out = mark_clashes({0: entry(C[CON]), 2.001: entry(C[RI])}, {CON: 2})
    assert dropped(out, 2.001) == []


def test_partial_overlap_both_positive_clashes():
    # BJ [1.8,2.3] overlaps CON [0,2] by positive length -> dropped
    out = mark_clashes({0: entry(C[CON]), 1.8: entry(C[BJ])}, {CON: 2, BJ: 0.5})
    assert dropped(out, 1.8) == [C[BJ]]


def test_positive_span_touching_positive_span_after_kept():
    # BJ [2,2.5] after CON [0,2] -> sequence
    out = mark_clashes({0: entry(C[CON]), 2: entry(C[BJ])}, {CON: 2, BJ: 0.5})
    assert dropped(out, 2) == []


def test_containment_clashes():
    # short MR fully inside long CON -> dropped
    out = mark_clashes({0: entry(C[CON]), 1: entry(C[MR])}, {CON: 5, MR: 0.5})
    assert dropped(out, 1) == [C[MR]]


def test_two_instants_different_years_no_clash():
    # CON instant at 0 and RI instant at 0.5 -> disjoint points
    out = mark_clashes({0: entry(C[CON]), 0.5: entry(C[RI])})
    assert dropped(out, 0.5) == []


def test_point_construction_at_end_of_mr_is_sequence():
    # CON point at 1, MR [0,1) ends there -> no overlap, both kept
    out = mark_clashes({0: entry(C[MR]), 1: entry(C[CON])}, {MR: 1})
    assert dropped(out, 0) == [] and dropped(out, 1) == []


def test_float_sum_point_three_rounding_makes_touch():
    # CON dur 0.1+0.2 -> end 0.30000000000000004 rounds to 0.3; MR at 0.3 touches -> kept
    out = mark_clashes({0: entry(C[CON]), 0.3: entry(C[MR])}, {CON: 0.1 + 0.2, MR: 1})
    assert dropped(out, 0.3) == []


def test_float_year_point_three_rounding_touch():
    # MR at year 0.1+0.2 touches CON [0,0.3] -> kept
    y = 0.1 + 0.2
    out = mark_clashes({0: entry(C[CON]), y: entry(C[MR])}, {CON: 0.3, MR: 1})
    assert dropped(out, y) == []


def test_float_point_at_noisy_end_is_kept():
    # RI at 0.3 with CON end 0.1+0.2: rounded equal, so RI sits on the (open) end -> kept
    out = mark_clashes({0: entry(C[CON]), 0.3: entry(C[RI])}, {CON: 0.1 + 0.2})
    assert dropped(out, 0.3) == []


def test_rounding_below_6_decimals_collapses_to_touch_positive():
    # MR at 1.9999999996 rounds to 2.0, touching CON [0,2]; both positive -> kept
    y = 1.9999999996
    out = mark_clashes({0: entry(C[CON]), y: entry(C[MR])}, {CON: 2, MR: 1})
    assert dropped(out, y) == []


def test_rounding_below_6_decimals_point_just_before_end_lands_on_end():
    # RI at 1.9999999996 rounds to 2.0 = CON end (open) -> kept
    y = 1.9999999996
    out = mark_clashes({0: entry(C[CON]), y: entry(C[RI])}, {CON: 2})
    assert dropped(out, y) == []


def test_rounding_above_6_decimals_separates():
    # RI at 2.000002 is distinct after rounding to 6 decimals -> kept
    y = 2.000002
    out = mark_clashes({0: entry(C[CON]), y: entry(C[RI])}, {CON: 2})
    assert dropped(out, y) == []


def test_one_third_duration_touch():
    # CON dur 1/3 ends at 0.333333333 after rounding; MR starting there -> touch, kept
    out = mark_clashes({0: entry(C[CON]), 0.333333333: entry(C[MR])}, {CON: 4 / 12, MR: 1})
    assert dropped(out, 0.333333333) == []


# ---------------------------------------------------------------------------
# Demolition backwards span
# ---------------------------------------------------------------------------

def test_demolition_span_is_forward_instant_inside():
    # DEM at 7 dur 3 -> [7,10]; RI at 8 inside -> dropped
    out = mark_clashes({7: entry(C[DEM]), 8: entry(C[RI])}, {DEM: 3})
    assert dropped(out, 8) == [C[RI]]


def test_demolition_span_not_backward():
    # DEM at 10 dur 3 -> [10,13] does NOT cover 9 -> RI kept
    out = mark_clashes({10: entry(C[DEM]), 9: entry(C[RI])}, {DEM: 3})
    assert dropped(out, 9) == []


def test_demolition_span_start_point_clashes_end_point_kept():
    # DEM [7,10): MI at 7 (start) dropped, MI at 10 (end) kept
    out = mark_clashes({7: entry(C[DEM], C[MI]), 10: entry(C[MI])}, {DEM: 3})
    assert dropped(out, 7) == [C[MI]] and dropped(out, 10) == []


def test_demolition_span_before_start_kept():
    # RI at 6.9 before [7,10] -> kept
    out = mark_clashes({10: entry(C[DEM]), 6.9: entry(C[RI])}, {DEM: 3})
    assert dropped(out, 6.9) == []


def test_reconstruction_starts_when_demolition_ends():
    # DEM at 49.5 [49.5,50] then reconstruction at 50 [50,52] -> sequence, both kept
    tl = {49.5: entry("demolition_cost", "ruc_demolition"),
          50: entry("cost_of_reconstruction_after_demolition", "ruc_reconstruction")}
    out = mark_clashes(tl, {DEM: 0.5, CON: 2})
    assert dropped(out, 49.5) == dropped(out, 50) == []
    assert out[50]["clash_detected"] is False


def test_instant_demolition_vs_construction_same_year_clashes():
    # DEM instant at 50 touches CON [50,52] start; instant -> overlap; demolition wins
    out = mark_clashes({50: entry(C[DEM], C[CON])}, {CON: 2})
    assert dropped(out, 50) == [C[CON]]
    assert kept(out, 50) == [C[DEM]]


def test_demolition_wins_even_when_construction_earlier_year():
    # CON [7,9] overlaps DEM [8,10]; DEM processed first -> CON dropped
    out = mark_clashes({7: entry(C[CON]), 8: entry(C[DEM])}, {CON: 2, DEM: 2})
    assert dropped(out, 7) == [C[CON]]
    assert dropped(out, 8) == []


def test_demolition_wins_construction_later_year():
    # CON [9,11] overlaps DEM [8,10] -> CON dropped
    out = mark_clashes({10: entry(C[DEM]), 9: entry(C[CON])}, {CON: 2, DEM: 2})
    assert dropped(out, 9) == [C[CON]]


def test_demolition_vs_demolition_overlap_both_kept():
    # DEM never blocks DEM
    out = mark_clashes({10: entry(C[DEM]), 11: entry(C[DEM])}, {DEM: 5})
    assert dropped(out, 10) == [] and dropped(out, 11) == []


def test_demolition_span_with_negative_years():
    # DEM at -2 dur 3 -> [-2,1]; RI at -1 inside -> dropped
    out = mark_clashes({-2: entry(C[DEM]), -1: entry(C[RI])}, {DEM: 3})
    assert dropped(out, -1) == [C[RI]]


# ---------------------------------------------------------------------------
# Chains / cascades
# ---------------------------------------------------------------------------

def test_three_constructions_cascade():
    # CON@0 [0,2] kept; CON@1 [1,3] dropped; CON@2.5 [2.5,4.5] overlaps only dropped one -> kept
    tl = {0: entry(C[CON]), 1: entry(C[CON]), 2.5: entry(C[CON])}
    out = mark_clashes(tl, {CON: 2})
    assert dropped(out, 0) == []
    assert dropped(out, 1) == [C[CON]]
    assert dropped(out, 2.5) == []


def test_instant_overlapping_dropped_and_kept_construction_is_dropped():
    # RI at 2.7 overlaps dropped CON@1 and kept CON@2.5 -> dropped
    tl = {0: entry(C[CON]), 1: entry(C[CON]), 2.5: entry(C[CON]), 2.7: entry(C[RI])}
    out = mark_clashes(tl, {CON: 2})
    assert dropped(out, 2.7) == [C[RI]]


def test_instant_overlapping_only_dropped_construction_kept():
    # RI at 2.2 overlaps CON@1 [1,3] (dropped) only (CON@0 ends 2, CON@2.5 starts later)
    tl = {0: entry(C[CON]), 1: entry(C[CON]), 2.5: entry(C[CON]), 2.2: entry(C[RI])}
    out = mark_clashes(tl, {CON: 2})
    assert dropped(out, 2.2) == []


def test_dropped_major_repair_does_not_block_maintenance():
    # CON [0,1] drops MR [0.5,1.5]; PM at 1.2 overlaps only MR -> kept
    tl = {0: entry(C[CON]), 0.5: entry(C[MR]), 1.2: entry(C[PM])}
    out = mark_clashes(tl, {CON: 1, MR: 1})
    assert dropped(out, 0.5) == [C[MR]]
    assert dropped(out, 1.2) == []


def test_demolition_drops_construction_which_then_blocks_nothing():
    # DEM [9,10] drops CON [9.5,11.5]; MR@11 overlaps only CON -> kept; PM@11 dropped by kept MR
    tl = {9: entry(C[DEM]), 9.5: entry(C[CON]), 11: entry(C[MR], C[PM])}
    out = mark_clashes(tl, {DEM: 1, CON: 2})
    assert dropped(out, 9.5) == [C[CON]]
    assert kept(out, 11) == [C[MR]]
    assert dropped(out, 11) == [C[PM]]


def test_dropped_blocker_blocks_nothing():
    # MR [1,4) overlaps CON [2,3) -> MR dropped. PM at 3.5 is inside MR's span but outside
    # CON's: since MR was dropped it blocks nothing, so PM is kept.
    out = mark_clashes({1: entry(C[MR]), 2: entry(C[CON]), 3.5: entry(C[PM])}, {MR: 3, CON: 1})
    assert dropped(out, 1) == [C[MR]]
    assert kept(out, 3.5) == [C[PM]]


def test_later_activity_at_earlier_year_still_loses():
    # MR [0,3] starts earlier than CON [1,2] but CON processed first -> MR dropped
    out = mark_clashes({0: entry(C[MR]), 1: entry(C[CON])}, {MR: 3, CON: 1})
    assert dropped(out, 0) == [C[MR]]
    assert dropped(out, 1) == []


def test_routine_inspection_with_duration_blocked_by_later_major_inspection():
    # RI [0,1]; MI instant at 0.5 is processed first and kept -> RI dropped
    out = mark_clashes({0: entry(C[RI]), 0.5: entry(C[MI])}, {RI: 1})
    assert dropped(out, 0) == [C[RI]]
    assert dropped(out, 0.5) == []


def test_construction_ascending_year_wins_regardless_of_insertion_order():
    # insertion order descending; year 4 processed first and kept
    tl = {5: entry(C[CON]), 4: entry(C[CON])}
    out = mark_clashes(tl, {CON: 2})
    assert dropped(out, 4) == []
    assert dropped(out, 5) == [C[CON]]


def test_string_years_sorted_numerically_not_lexicographically():
    # "10" vs "9": numerically 9 is earlier -> "9" wins
    tl = {"10": entry(C[CON]), "9": entry(C[CON])}
    out = mark_clashes(tl, {CON: 2})
    assert dropped(out, "9") == []
    assert dropped(out, "10") == [C[CON]]


def test_major_repair_blocks_maintenance_at_start_not_end():
    # MR [5,6): PM at 5 and 5.5 dropped; PM at 6 (end) kept
    tl = {5: entry(C[MR], C[PM]), 5.5: entry(C[PM]), 6: entry(C[PM])}
    out = mark_clashes(tl, {MR: 1})
    assert dropped(out, 5) == [C[PM]] and dropped(out, 5.5) == [C[PM]]
    assert dropped(out, 6) == []


def test_bearing_and_expansion_joint_same_year_both_kept():
    # separate activities, neither blocks the other
    out = mark_clashes({25: entry(C[BJ], C[EJ])}, {BJ: 0.01, EJ: 0.01})
    assert dropped(out, 25) == []
    assert kept(out, 25) == [C[BJ], C[EJ]]


def test_major_repair_and_bearing_and_maintenance_mix():
    # MR+BJ+PM same year: only PM dropped (by MR); BJ coexists with both
    out = mark_clashes({7: entry(C[PM], C[BJ], C[MR])})
    assert dropped(out, 7) == [C[PM]]
    assert kept(out, 7) == [C[BJ], C[MR]]


def test_major_repair_blocks_overlapping_major_repair():
    # MR [0,5) still running at 1 -> the second repair is dropped; one at 5 is a sequence
    out = mark_clashes({0: entry(C[MR]), 1: entry(C[MR]), 5: entry(C[MR])}, {MR: 5})
    assert dropped(out, 0) == [] and dropped(out, 1) == [C[MR]] and dropped(out, 5) == []


# ---------------------------------------------------------------------------
# Same-year grouping / multiple activities
# ---------------------------------------------------------------------------

def test_all_seven_activities_same_year_demolition_survives():
    # DEM wins over everything; CON is dropped so it blocks nothing; others all blocked by DEM
    names = [C[a] for a in ACTIVITIES]
    out = mark_clashes({1: entry(*names)})
    assert kept(out, 1) == [C[DEM]]
    assert dropped(out, 1) == names[1:]
    assert out[1]["clash_detected"] is True


def test_all_seven_activities_reverse_order_lists_follow_input_order():
    # output lists follow component order, not activity order
    names = [C[a] for a in reversed(ACTIVITIES)]
    out = mark_clashes({1: entry(*names)})
    assert kept(out, 1) == [C[DEM]]
    assert dropped(out, 1) == names[:-1]


def test_every_known_component_same_year():
    # all demolition components kept together, every other component dropped
    names = list(ACTIVITY_OF)
    out = mark_clashes({3: entry(*names)})
    assert kept(out, 3) == [n for n in names if ACTIVITY_OF[n] == DEM]
    assert dropped(out, 3) == [n for n in names if ACTIVITY_OF[n] != DEM]


def test_every_known_component_except_demolition_same_year():
    # without demolition, construction wins over everything else
    names = [n for n in ACTIVITY_OF if ACTIVITY_OF[n] != DEM]
    out = mark_clashes({3: entry(*names)})
    assert kept(out, 3) == [n for n in names if ACTIVITY_OF[n] == CON]
    assert dropped(out, 3) == [n for n in names if ACTIVITY_OF[n] != CON]


def test_components_of_same_activity_dropped_together():
    # all four MR components dropped as one event
    mr = [n for n in ACTIVITY_OF if ACTIVITY_OF[n] == MR]
    out = mark_clashes({0: entry(C[CON], *mr)})
    assert dropped(out, 0) == mr
    assert kept(out, 0) == [C[CON]]


def test_components_of_same_activity_kept_together():
    # PM components all kept when no blocker
    pm = ["periodic_maintenance", "periodic_carbon_costs"]
    out = mark_clashes({0: entry(*pm, C[BJ])})
    assert kept(out, 0) == pm + [C[BJ]]


def test_interleaved_component_order_preserved_in_lists():
    # lists preserve original interleaved order
    names = ["routine_inspection_costs", "initial_construction_cost", "periodic_maintenance",
             "mystery_cost", "initial_road_user_cost", "periodic_carbon_costs"]
    out = mark_clashes({0: entry(*names)})
    assert dropped(out, 0) == ["routine_inspection_costs", "periodic_maintenance", "periodic_carbon_costs"]
    assert kept(out, 0) == ["initial_construction_cost", "mystery_cost", "initial_road_user_cost"]


def test_major_inspection_and_routine_same_year():
    # MI blocks RI
    out = mark_clashes({4: entry(C[RI], C[MI])})
    assert dropped(out, 4) == [C[RI]]
    assert kept(out, 4) == [C[MI]]


def test_inspections_coexist_with_repairs():
    # MR does not block MI or RI; RI dropped only by MI
    out = mark_clashes({4: entry(C[MR], C[RI])})
    assert dropped(out, 4) == []


# ---------------------------------------------------------------------------
# Unknown components
# ---------------------------------------------------------------------------

def test_unknown_component_never_dropped_with_construction():
    # unknown names are always recommended
    out = mark_clashes({0: entry(C[CON], "foo_cost")})
    assert kept(out, 0) == [C[CON], "foo_cost"]


def test_unknown_component_never_blocks():
    # unknown alone next to an inspection -> nothing dropped
    out = mark_clashes({0: entry("foo", C[RI], "bar")})
    assert dropped(out, 0) == []
    assert kept(out, 0) == ["foo", C[RI], "bar"]


def test_unknown_component_case_variant_is_unknown():
    # mapping is case-sensitive: "Initial_Construction_Cost" is unknown and blocks nothing
    out = mark_clashes({0: entry("Initial_Construction_Cost", C[RI])})
    assert dropped(out, 0) == []


def test_unknown_empty_string_and_activity_name_as_component():
    # "" and "construction" (activity name, not component name) are unknown
    out = mark_clashes({0: entry("", "construction", C[RI])})
    assert dropped(out, 0) == []
    assert kept(out, 0) == ["", "construction", C[RI]]


def test_only_unknown_components_everywhere():
    # no known activity -> no clash anywhere
    tl = {y: entry("x", "y") for y in range(20)}
    out = mark_clashes(tl, {CON: 100})
    assert all(not out[y]["clash_detected"] for y in tl)


def test_unknown_component_survives_full_wipeout():
    # even when everything known is dropped, the unknown stays
    out = mark_clashes({1: entry(C[DEM], "zzz", C[CON], C[RI])})
    assert kept(out, 1) == [C[DEM], "zzz"]
    assert dropped(out, 1) == [C[CON], C[RI]]


# ---------------------------------------------------------------------------
# Output structure, ordering, immutability
# ---------------------------------------------------------------------------

def test_empty_timeline_returns_empty_dict():
    # nothing to do
    out = mark_clashes({})
    assert out == {}
    assert isinstance(out, dict)


def test_empty_components():
    # entry without components: no clash, empty lists
    out = mark_clashes({0: entry()})
    assert out[0]["clash_detected"] is False
    assert out[0]["clashing_components"] == []
    assert out[0]["recommended_components"] == []
    assert out[0]["components"] == {}


def test_missing_components_key():
    # ASSUMPTION: an entry without "components" is treated as having no components (no raise)
    out = mark_clashes({0: {"pwf": 1.0, "inflation_factor": 1.0}, 1: entry(C[CON])})
    assert out[0]["clash_detected"] is False
    assert out[0]["clashing_components"] == []
    assert out[0]["recommended_components"] == []
    assert out[0]["pwf"] == 1.0


def test_entry_not_a_dict_raises():
    # ASSUMPTION: a non-dict year entry is invalid input and raises
    with pytest.raises((TypeError, AttributeError, ValueError)):
        mark_clashes({0: None})


def test_output_keys_same_order_and_types():
    # keys must be the exact same objects in the same order
    k_str = "6.5"
    tl = {3: entry(C[RI]), k_str: entry(C[MI]), 1.25: entry(C[PM]), 0: entry(C[CON])}
    out = mark_clashes(tl)
    assert list(out) == list(tl)
    assert [type(k) for k in out] == [type(k) for k in tl]
    assert any(k is k_str for k in out)


def test_output_is_new_dict_and_new_entries():
    # output and its entries are new objects
    tl = {0: entry(C[CON])}
    out = mark_clashes(tl)
    assert out is not tl
    assert out[0] is not tl[0]


def test_extra_keys_preserved():
    # unknown entry keys copied through unchanged
    tl = {0: entry(C[CON], C[RI], note="hello", nested={"a": [1, 2]}, discount=0.07)}
    out = mark_clashes(tl)
    assert out[0]["note"] == "hello"
    assert out[0]["nested"] == {"a": [1, 2]}
    assert out[0]["discount"] == 0.07
    assert out[0]["pwf"] == 1.0 and out[0]["inflation_factor"] == 1.0


def test_components_dict_kept_full_and_unchanged():
    # dropped components still appear in "components" with original values and order
    comps = {C[RI]: 5.0, C[CON]: -3.0, "x": 0.0}
    tl = {0: {"pwf": 0.5, "inflation_factor": 2.0, "components": dict(comps)}}
    out = mark_clashes(tl)
    assert out[0]["components"] == comps
    assert list(out[0]["components"]) == list(comps)


def test_exact_output_entry_shape():
    # entry = original keys + the three new keys, nothing else
    tl = {0: entry(C[CON], C[RI], extra=1)}
    out = mark_clashes(tl)
    assert set(out[0]) == {"pwf", "inflation_factor", "components", "extra",
                           "clash_detected", "clashing_components", "recommended_components"}
    assert isinstance(out[0]["clashing_components"], list)
    assert isinstance(out[0]["recommended_components"], list)
    assert out[0]["clash_detected"] is True


def test_input_timeline_not_mutated():
    # deep equality before/after
    tl = {0: entry(C[CON], C[RI], extra=[1]), "2.5": entry(C[MR], C[PM]), 10: entry(C[DEM])}
    snap = copy.deepcopy(tl)
    mark_clashes(tl, {CON: 3, DEM: 1})
    assert tl == snap
    assert list(tl) == list(snap)
    assert all("clash_detected" not in e for e in tl.values())


def test_durations_not_mutated():
    # durations dict unchanged and no keys added
    d = {CON: 2}
    snap = dict(d)
    mark_clashes({0: entry(C[CON])}, d)
    assert d == snap


def test_mutating_output_does_not_touch_input():
    # top-level copy: editing output entry does not affect input
    tl = {0: entry(C[CON])}
    out = mark_clashes(tl)
    out[0]["pwf"] = 999
    out[0]["clashing_components"].append("x")
    assert tl[0]["pwf"] == 1.0
    assert "clashing_components" not in tl[0]


def test_stale_clash_keys_in_input_overwritten():
    # stale flags on input are replaced by fresh results
    e = entry(C[RI])
    e["clash_detected"] = True
    e["clashing_components"] = [C[RI]]
    e["recommended_components"] = []
    out = mark_clashes({0: e})
    assert out[0]["clash_detected"] is False
    assert out[0]["clashing_components"] == []
    assert out[0]["recommended_components"] == [C[RI]]


def test_idempotent_on_own_output():
    # running on output gives the same clash results
    tl = {0: entry(C[CON], C[RI]), 1: entry(C[MR], C[PM]), 3: entry(C[MI], C[RI])}
    d = {CON: 1.5}
    out1 = mark_clashes(tl, d)
    out2 = mark_clashes(out1, d)
    assert out1 == out2


def test_cost_values_irrelevant():
    # zero / negative / NaN / None costs do not change the decision
    tl = {0: {"pwf": 1.0, "inflation_factor": 1.0,
              "components": {C[CON]: 0.0, C[RI]: float("nan"), "recycling_cost": -1e9, C[PM]: None}}}
    out = mark_clashes(tl)
    # DEM (recycling) wins; CON, RI, PM dropped
    assert kept(out, 0) == ["recycling_cost"]
    assert dropped(out, 0) == [C[CON], C[RI], C[PM]]


def test_missing_pwf_and_inflation_ok():
    # ASSUMPTION: pwf/inflation_factor are not needed for clash detection; missing them is fine
    out = mark_clashes({0: {"components": {C[CON]: 1, C[RI]: 1}}})
    assert dropped(out, 0) == [C[RI]]
    assert "pwf" not in out[0]


# ---------------------------------------------------------------------------
# Year key types
# ---------------------------------------------------------------------------

def test_string_fractional_year_overlaps_float_construction():
    # "6.5" inside CON [6,7]
    out = mark_clashes({6.0: entry(C[CON]), "6.5": entry(C[RI])}, {CON: 1})
    assert dropped(out, "6.5") == [C[RI]]


def test_string_and_int_same_numeric_year_clash():
    # "1" and 1.0 are the same instant -> CON at "1" drops RI at 1.0; both keys kept in output
    tl = {"1": entry(C[CON]), 1.0: entry(C[RI])}
    out = mark_clashes(tl)
    assert list(out) == ["1", 1.0]
    assert dropped(out, 1.0) == [C[RI]]
    assert dropped(out, "1") == []


def test_duplicate_looking_years_demolition_both_kept():
    # DEM does not block DEM regardless of key duplication
    tl = {"2": entry(C[DEM]), 2: entry(C[DEM])}
    out = mark_clashes(tl)
    assert dropped(out, "2") == [] and dropped(out, 2) == []


def test_string_year_with_whitespace():
    # ASSUMPTION: string years are parsed with float(), which tolerates surrounding whitespace
    out = mark_clashes({0: entry(C[CON]), " 1.5 ": entry(C[RI])}, {CON: 2})
    assert dropped(out, " 1.5 ") == [C[RI]]


def test_string_negative_year():
    # "-3.5" parses as negative year, inside CON [-4,-2]
    out = mark_clashes({-4: entry(C[CON]), "-3.5": entry(C[RI])}, {CON: 2})
    assert dropped(out, "-3.5") == [C[RI]]


def test_string_scientific_notation_year():
    # ASSUMPTION: "1e1" is accepted as year 10.0 (float() parsing)
    out = mark_clashes({10: entry(C[CON]), "1e1": entry(C[RI])})
    assert dropped(out, "1e1") == [C[RI]]


def test_non_numeric_string_year_raises():
    # ASSUMPTION: unparsable year keys raise ValueError
    with pytest.raises(ValueError):
        mark_clashes({"abc": entry(C[CON])})


def test_none_year_raises():
    # ASSUMPTION: None as a year key is invalid and raises
    with pytest.raises((TypeError, ValueError)):
        mark_clashes({None: entry(C[CON])})


def test_negative_years_work():
    # negative years behave like any others
    out = mark_clashes({-5: entry(C[CON]), -4: entry(C[RI]), -2.5: entry(C[RI])}, {CON: 2})
    assert dropped(out, -4) == [C[RI]]
    assert dropped(out, -2.5) == []


def test_huge_years():
    # very large years still compare correctly
    big = 1e12
    out = mark_clashes({big: entry(C[CON]), big + 0.5: entry(C[RI]), big + 2: entry(C[RI])}, {CON: 1})
    assert dropped(out, big + 0.5) == [C[RI]]
    assert dropped(out, big + 2) == []


def test_huge_int_year():
    # big ints (beyond float precision of 1) still work
    y = 10 ** 15
    out = mark_clashes({y: entry(C[CON], C[RI])})
    assert dropped(out, y) == [C[RI]]


def test_mixed_key_types_order_preserved():
    # int, float, str keys all preserved in order
    tl = {"3": entry(C[RI]), 1: entry(C[CON]), 2.0: entry(C[PM]), "0.5": entry(C[MI])}
    out = mark_clashes(tl, {CON: 2.5})
    assert list(out) == ["3", 1, 2.0, "0.5"]
    assert dropped(out, "3") == [C[RI]]  # 3 within [1,3.5]
    assert dropped(out, 2.0) == [C[PM]]
    assert dropped(out, "0.5") == []


# ---------------------------------------------------------------------------
# Durations argument
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("d", [None, {}, {"unknown_activity": 50}])
def test_durations_none_empty_unknown_all_instants(d):
    # None / {} / unknown-only all mean every activity is an instant
    tl = {0: entry(C[CON]), 0.5: entry(C[RI]), 1: entry(C[RI])}
    out = mark_clashes(tl, d) if d is not None else mark_clashes(tl)
    assert dropped(out, 0.5) == [] and dropped(out, 1) == []


def test_durations_explicit_none_equals_default():
    # passing None explicitly equals omitting
    tl = {0: entry(C[CON], C[RI]), 1: entry(C[MR], C[PM])}
    assert mark_clashes(tl, None) == mark_clashes(tl)


def test_durations_unknown_key_ignored_alongside_known():
    # unknown activity in durations does not raise, known ones apply
    out = mark_clashes({0: entry(C[CON]), 1: entry(C[RI])}, {CON: 2, "foo": 9, "": 1})
    assert dropped(out, 1) == [C[RI]]


def test_duration_zero_explicit_same_as_missing():
    # explicit 0 == missing
    tl = {0: entry(C[CON]), 0.5: entry(C[RI])}
    assert mark_clashes(tl, {CON: 0}) == mark_clashes(tl)


def test_duration_int_and_float_equivalent():
    # 2 and 2.0 give the same result
    tl = {0: entry(C[CON]), 2: entry(C[RI]), 1: entry(C[MR])}
    assert mark_clashes(tl, {CON: 2}) == mark_clashes(tl, {CON: 2.0})


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
@pytest.mark.parametrize("path", [
    ("general_parameters", "construction_period_months"),
    ("use_stage", "major", "repair", "duration_in_months"),
    ("use_stage", "replacement_of_bearings", "duration_in_days"),
    ("end_of_life", "demolition", "duration_in_months"),
], ids=["construction", "major_repair", "replacement", "demolition"])
def test_nan_or_inf_duration_rejected_by_inputs(path, bad):
    # a NaN/inf duration would silently switch off clash detection, so the validator rejects it
    from fixed_inputs.Input import Input
    data = copy.deepcopy(Input)
    block = data
    for key in path[:-1]:
        block = block[key]
    block[path[-1]] = bad
    checked = validate_input(data)
    assert not checked["success"]
    assert any(".".join(path) in error for error in checked["errors"])


def test_non_numeric_duration_raises():
    # ASSUMPTION: non-numeric durations raise (TypeError or ValueError)
    with pytest.raises((TypeError, ValueError)):
        mark_clashes({0: entry(C[CON])}, {CON: "two years"})


def test_tiny_duration_below_rounding_takes_no_time():
    # CON 1e-12 rounds to [0,0): it takes no time, so MR at 0 is not blocked
    out = mark_clashes({0: entry(C[CON], C[MR])}, {CON: 1e-12, MR: 1})
    assert dropped(out, 0) == []


def test_durations_unused_activity_does_not_matter():
    # durations for an activity not in the timeline change nothing
    tl = {0: entry(C[RI]), 1: entry(C[MI])}
    assert mark_clashes(tl, {CON: 100, DEM: 100}) == mark_clashes(tl)


def test_very_long_construction_blocks_everything_after():
    # CON dur 1000 at year 0 drops every later RI up to 1000
    tl = {0: entry(C[CON])}
    for y in range(1, 1001, 50):
        tl[y] = entry(C[RI])
    out = mark_clashes(tl, {CON: 1000})
    assert all(dropped(out, y) == [C[RI]] for y in tl if y != 0)


# ---------------------------------------------------------------------------
# Stress / invariants
# ---------------------------------------------------------------------------

def test_10000_years_inspections():
    # MI and RI every year: every RI dropped, every MI kept
    tl = {y: entry(C[MI], C[RI]) for y in range(10000)}
    out = mark_clashes(tl)
    assert len(out) == 10000
    assert all(dropped(out, y) == [C[RI]] and kept(out, y) == [C[MI]] for y in tl)


def test_10000_years_construction_sequences_no_clash():
    # CON dur 1 every year: consecutive spans only touch -> all kept
    tl = {y: entry(C[CON]) for y in range(10000)}
    out = mark_clashes(tl, {CON: 1})
    assert not any(out[y]["clash_detected"] for y in tl)


def test_10000_years_construction_alternating_drops():
    # CON dur 1.5 every year: year 0 kept, 1 dropped, 2 kept (overlaps only dropped 1), ...
    tl = {y: entry(C[CON]) for y in range(10000)}
    out = mark_clashes(tl, {CON: 1.5})
    for y in tl:
        assert out[y]["clash_detected"] is (y % 2 == 1)


def test_10000_years_performance():
    # ASSUMPTION: 10,000 years with several activities each must finish in under 5 seconds
    tl = {y: entry(C[CON], C[MR], C[MI], C[RI], C[PM], C[BJ], C[EJ]) for y in range(0, 20000, 2)}
    t0 = time.perf_counter()
    out = mark_clashes(tl, {CON: 0.5, MR: 0.25})
    elapsed = time.perf_counter() - t0
    assert elapsed < 5.0
    assert_partition(out, tl)
    # CON at each year drops everything else in that year
    assert all(kept(out, y) == [C[CON]] for y in tl)


def test_partition_invariant_messy_timeline():
    # every component is in exactly one list, in original order
    tl = {}
    names = list(ACTIVITY_OF) + ["unk1", "unk2"]
    for i in range(300):
        y = (i * 0.37) % 60 - 5
        tl[round(y, 3) if i % 3 else str(round(y, 3))] = entry(*names[i % 7: i % 7 + 9])
    out = mark_clashes(tl, {CON: 1.3, DEM: 0.7, MR: 0.4, BJ: 0.2, EJ: 0.2})
    assert list(out) == list(tl)
    assert_partition(out, tl)


# ---------------------------------------------------------------------------
# Realistic integration
# ---------------------------------------------------------------------------

def test_realistic_lifecycle():
    # construction 2y, inspections, repair, end-of-life demolition + reconstruction
    tl = {
        0: entry("initial_construction_cost", "initial_road_user_cost", "time_cost_of_loan"),
        1: entry("routine_inspection_costs"),
        2: entry("routine_inspection_costs"),
        3: entry("routine_inspection_costs"),
        5: entry("major_inspection_costs", "routine_inspection_costs", "periodic_maintenance"),
        15: entry("major_repair_cost", "periodic_maintenance", "routine_inspection_costs"),
        49.5: entry("demolition_cost", "recycling_cost", "routine_inspection_costs"),
        50: entry("cost_of_reconstruction_after_demolition", "routine_inspection_costs"),
        51: entry("major_inspection_costs"),
        52: entry("routine_inspection_costs", "periodic_maintenance"),
    }
    out = mark_clashes(tl, {CON: 2, DEM: 0.5, MR: 0.5})
    assert dropped(out, 0) == []
    assert dropped(out, 1) == ["routine_inspection_costs"]  # inside construction
    assert dropped(out, 2) == []  # at construction end (opening day): [0,2) does not hold 2
    assert dropped(out, 3) == []
    assert dropped(out, 5) == ["routine_inspection_costs"]  # MI blocks RI
    assert dropped(out, 15) == ["periodic_maintenance"]  # MR blocks PM
    assert dropped(out, 49.5) == ["routine_inspection_costs"]  # demolition start [49.5,50]
    assert kept(out, 49.5) == ["demolition_cost", "recycling_cost"]
    assert dropped(out, 50) == ["routine_inspection_costs"]  # demolition end / rebuild start
    assert kept(out, 50) == ["cost_of_reconstruction_after_demolition"]
    assert dropped(out, 51) == ["major_inspection_costs"]  # inside reconstruction [50,52]
    assert dropped(out, 52) == []  # at rebuild end: [50,52) does not hold 52


# ---------------------------------------------------------------------------
# durations_from_inputs
# ---------------------------------------------------------------------------

def stage(cp=24, dem=6, repair=0, days=0):
    return {
        "general_parameters": {"construction_period_months": cp},
        "end_of_life": {"demolition": {"duration_in_months": dem}},
        "use_stage": {
            "major": {"repair": {"duration_in_months": repair}},
            "replacement_of_bearings": {"duration_in_days": days},
            "replacement_of_expansion_joints": {"duration_in_days": days},
        },
    }


def test_dfi_typical_values():
    # months/12 and days/DAYS_IN_YEAR
    d = durations_from_inputs(stage(cp=24, dem=6, repair=3, days=DAYS_IN_YEAR / 5))
    assert d[CON] == pytest.approx(2.0)
    assert d[DEM] == pytest.approx(0.5)
    assert d[MR] == pytest.approx(0.25)
    assert d[BJ] == pytest.approx(0.2)
    assert d[EJ] == pytest.approx(0.2)


def test_dfi_only_five_keys():
    # exactly the five activities with a duration
    d = durations_from_inputs(stage(repair=3, days=90))
    assert set(d) == {CON, DEM, MR, BJ, EJ}


def test_dfi_missing_repair_duration_raises_keyerror():
    # The validator requires every duration, so a missing one is a KeyError here
    sp = stage()
    del sp["use_stage"]["major"]["repair"]["duration_in_months"]
    with pytest.raises(KeyError):
        durations_from_inputs(sp)


def test_dfi_missing_replacement_days_raises_keyerror():
    sp = stage()
    del sp["use_stage"]["replacement_of_bearings"]["duration_in_days"]
    with pytest.raises(KeyError):
        durations_from_inputs(sp)


def test_dfi_gregorian_year():
    # a year is DAYS_IN_YEAR days
    sp = stage(days=DAYS_IN_YEAR)
    assert durations_from_inputs(sp)[BJ] == pytest.approx(1.0)


def test_dfi_fractional_months():
    # non-integer months allowed
    d = durations_from_inputs(stage(cp=18.5, dem=1.5, repair=0.5))
    assert d[CON] == pytest.approx(18.5 / 12)
    assert d[DEM] == pytest.approx(1.5 / 12)
    assert d[MR] == pytest.approx(0.5 / 12)


def test_dfi_zero_everything():
    # zeros give instants
    d = durations_from_inputs(stage(cp=0, dem=0, repair=0, days=0))
    assert d == {CON: 0, DEM: 0, MR: 0, BJ: 0, EJ: 0}


def test_dfi_returns_numbers():
    # values are real numbers (float or int)
    d = durations_from_inputs(stage(repair=3, days=90))
    assert all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in d.values())


def test_dfi_ignores_extra_keys():
    # unrelated data in stage_params does not matter
    sp = stage(repair=3, days=90)
    sp["general_parameters"]["random"] = "x"
    sp["something_else"] = {"a": 1}
    sp["use_stage"]["major"]["repair"]["cost_per_repair"] = 123
    d = durations_from_inputs(sp)
    assert d[CON] == pytest.approx(2.0) and d[MR] == pytest.approx(0.25)


def test_dfi_does_not_mutate_input():
    # input untouched, no defaults written back
    sp = stage()
    snap = copy.deepcopy(sp)
    durations_from_inputs(sp)
    assert sp == snap


def test_dfi_missing_construction_period_raises_keyerror():
    # ASSUMPTION: required keys accessed with [] -> KeyError when absent
    sp = stage()
    del sp["general_parameters"]["construction_period_months"]
    with pytest.raises(KeyError):
        durations_from_inputs(sp)


def test_dfi_missing_demolition_duration_raises_keyerror():
    # ASSUMPTION: required demolition duration missing -> KeyError
    sp = stage()
    del sp["end_of_life"]["demolition"]["duration_in_months"]
    with pytest.raises(KeyError):
        durations_from_inputs(sp)


def test_dfi_missing_use_stage_section_raises_keyerror():
    # ASSUMPTION: missing "use_stage" section -> KeyError (spec uses [] access)
    sp = stage()
    del sp["use_stage"]
    with pytest.raises(KeyError):
        durations_from_inputs(sp)


def test_dfi_result_feeds_mark_clashes():
    # end-to-end: 24-month construction drops an inspection at year 1.5, keeps one at 2.5
    d = durations_from_inputs(stage(cp=24, dem=6))
    tl = {0: entry(C[CON]), 1.5: entry(C[RI]), 2.5: entry(C[RI])}
    out = mark_clashes(tl, d)
    assert dropped(out, 1.5) == [C[RI]]
    assert dropped(out, 2.5) == []


def test_dfi_months_divisible_produce_touching_sequence():
    # 6-month demolition at 30, then 24-month reconstruction as it ends: sequence, nothing dropped
    d = durations_from_inputs(stage(cp=24, dem=6))
    out = mark_clashes({30: entry(C[DEM]), 30.5: entry("cost_of_reconstruction_after_demolition")}, d)
    assert dropped(out, 30) == dropped(out, 30.5) == []


def test_zero_duration_activity_blocks_nothing():
    # Demolition entered with 0 duration at 5 takes no time, so the repair [4,6) goes ahead
    assert dropped_events([(5, "demolition"), (4, "major_repair")],
                          {"demolition": 0, "major_repair": 2}) == set()
