"""Unit tests for present_worth_factor.py.

Expected years are worked out by hand, never by calling the code under test.

Hand case (H): analysis period 30, service life 10, construction 1 year, demolition 1 year.
    Cycle = 1 + 10 + 1 = 12 years. Cycles start at 0, 12 and 24.
    Demolitions start at 11 and 23; the rebuilds start at 12 and 24. Final demolition at 29.
    Use stage, every 3 years: op start + k x 3, k x 3 < 10, year < 29 -> 4 7 10 | 16 19 22 | 28.
"""

import pytest

from three_ps_lcca_core.core.stage_cost_v2.present_worth_factor import (
    demolition_spwi,
    sum_of_present_worth_factor,
)

HAND_CASE = dict(inflation_rate=0, discount_rate=0, analysis_period=30, service_life=10,
                 construction_period=1)


def test_use_stage_years_of_hand_case():
    result = sum_of_present_worth_factor(**HAND_CASE, interval=3, demolition_duration=1)
    assert list(result["breakdown"]["year_to_pwf"]) == [4, 7, 10, 16, 19, 22, 28]
    assert result["total"] == 7


def test_interval_at_or_above_service_life_has_no_event():
    result = sum_of_present_worth_factor(**HAND_CASE, interval=20, demolition_duration=1)
    assert result["breakdown"]["year_to_pwf"] == {}
    assert result["total"] == 0


def test_use_stage_total_is_discounted():
    ratio = 1.05 / 1.10
    result = sum_of_present_worth_factor(inflation_rate=5, discount_rate=10, analysis_period=10,
                                         interval=4, service_life=10)
    # 12 is not below the service life 10, so only years 4 and 8.
    assert list(result["breakdown"]["year_to_pwf"]) == [4, 8]
    assert result["total"] == pytest.approx(ratio ** 4 + ratio ** 8, rel=1e-12)


def test_month_interval_has_no_float_noise():
    result = sum_of_present_worth_factor(inflation_rate=0, discount_rate=0, analysis_period=1,
                                         interval=7 / 12, service_life=1)
    assert list(result["breakdown"]["year_to_pwf"]) == [0.583333333]


def test_use_stage_without_debug_has_only_total():
    result = sum_of_present_worth_factor(**HAND_CASE, interval=3, demolition_duration=1, debug=False)
    assert result == {"total": 7}


def test_end_of_life_years_of_hand_case():
    result = demolition_spwi(**HAND_CASE, demolition_duration_years=1)
    assert list(result["demolition_breakdown"]) == [11, 23]
    assert list(result["reconstruction_breakdown"]) == [12, 24]
    assert list(result["final_demolition_breakdown"]) == [29]
    assert (result["demolition"], result["reconstruction"], result["final_demolition"]) == (2, 2, 1)


def test_rebuild_that_is_not_complete_before_final_demolition_is_dropped():
    # Final demolition at 24. The rebuild after the demolition at 23 is complete at 25 > 24.
    result = demolition_spwi(**{**HAND_CASE, "analysis_period": 25}, demolition_duration_years=1)
    assert list(result["demolition_breakdown"]) == [11]
    assert list(result["reconstruction_breakdown"]) == [12]
    assert list(result["final_demolition_breakdown"]) == [24]


def test_zero_month_demolition_at_final_start_is_the_final_demolition():
    # Cycle = 10 years. The demolition at 30 is the final demolition, not one more.
    result = demolition_spwi(inflation_rate=0, discount_rate=0, analysis_period=30, service_life=10)
    assert list(result["demolition_breakdown"]) == [10, 20]
    assert list(result["reconstruction_breakdown"]) == [10, 20]
    assert list(result["final_demolition_breakdown"]) == [30]


def test_analysis_period_shorter_than_service_life_demolishes_at_its_end():
    # Allowed: the bridge is demolished early, at the end of the analysis period.
    # Analysis 25, service life 40: no demolition or rebuild in the cycle; final demolition at 24.
    case = {**HAND_CASE, "analysis_period": 25, "service_life": 40}
    result = demolition_spwi(**case, demolition_duration_years=1)
    assert result["demolition_breakdown"] == {}
    assert result["reconstruction_breakdown"] == {}
    assert list(result["final_demolition_breakdown"]) == [24]
    # Use stage, every 5 years from year 1: 6 11 16 21 (26 is not before 24).
    use = sum_of_present_worth_factor(**case, interval=5, demolition_duration=1)
    assert list(use["breakdown"]["year_to_pwf"]) == [6, 11, 16, 21]


def test_end_of_life_without_debug_has_no_breakdown():
    result = demolition_spwi(**HAND_CASE, demolition_duration_years=1, debug=False)
    assert result == {"demolition": 2, "reconstruction": 2, "final_demolition": 1}

