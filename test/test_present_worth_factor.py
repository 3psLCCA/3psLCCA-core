"""Unit tests for present_worth_factor.py.

Expected years are worked out by hand, never by calling the code under test.

Hand case (H): analysis period 30, service life 10, construction 1 year, demolition 1 year.
    Cycle = 1 + 10 + 1 = 12 years. Cycles start at 0, 12 and 24.
    Demolitions start at 11 and 23; the rebuilds start at 12 and 24. Final demolition at 29.
    Use stage, every 3 years: use start + k x 3, k x 3 < 10, year < 29 -> 4 7 10 | 16 19 22 | 28.
"""

import pytest

from three_ps_lcca_core.core.stage_cost.present_worth_factor import (
    end_of_life_years,
    ratio,
    spwf,
    use_stage_years,
)

HAND_CASE = dict(analysis_period=30, service_life=10, construction_years=1, demolition_years=1)


def test_use_stage_years_of_hand_case():
    assert use_stage_years(**HAND_CASE, interval=3) == [4, 7, 10, 16, 19, 22, 28]


def test_interval_at_or_above_service_life_has_no_event():
    assert use_stage_years(**HAND_CASE, interval=20) == []


def test_use_stage_total_is_discounted():
    r = ratio(inflation_rate_percent=5, discount_rate_percent=10)
    assert r == pytest.approx(1.05 / 1.10, rel=1e-12)
    years = use_stage_years(analysis_period=10, service_life=10, interval=4)
    # 12 is not below the service life 10, so only years 4 and 8.
    assert years == [4, 8]
    assert spwf(r, years) == pytest.approx(r ** 4 + r ** 8, rel=1e-12)


def test_zero_rates_give_one_per_event():
    assert spwf(ratio(0, 0), use_stage_years(**HAND_CASE, interval=3)) == 7


def test_month_interval_has_no_float_noise():
    assert use_stage_years(analysis_period=1, service_life=1, interval=7 / 12) == [0.583333333]


def test_end_of_life_years_of_hand_case():
    assert end_of_life_years(**HAND_CASE) == {
        "demolition": [11, 23],
        "reconstruction": [12, 24],
        "final_demolition": [29],
    }


def test_rebuild_that_is_not_complete_before_final_demolition_is_dropped():
    # Final demolition at 24. The rebuild after the demolition at 23 is complete at 25 > 24.
    assert end_of_life_years(**{**HAND_CASE, "analysis_period": 25}) == {
        "demolition": [11],
        "reconstruction": [12],
        "final_demolition": [24],
    }


def test_zero_month_demolition_at_final_start_is_the_final_demolition():
    # Cycle = 10 years. The demolition at 30 is the final demolition, not one more.
    assert end_of_life_years(analysis_period=30, service_life=10) == {
        "demolition": [10, 20],
        "reconstruction": [10, 20],
        "final_demolition": [30],
    }


def test_analysis_period_shorter_than_service_life_demolishes_at_its_end():
    # Allowed: the bridge is demolished early, at the end of the analysis period.
    # Analysis 25, service life 40: no demolition or rebuild in the cycle; final demolition at 24.
    case = {**HAND_CASE, "analysis_period": 25, "service_life": 40}
    assert end_of_life_years(**case) == {"demolition": [], "reconstruction": [], "final_demolition": [24]}
    # Use stage, every 5 years from year 1: 6 11 16 21 (26 is not before 24).
    assert use_stage_years(**case, interval=5) == [6, 11, 16, 21]


@pytest.mark.parametrize("interval", [0, -1, float("nan")])
def test_interval_not_above_zero_is_an_error(interval):
    # The year loop would never end
    with pytest.raises(ValueError, match="interval must be above 0"):
        use_stage_years(**HAND_CASE, interval=interval)


def test_zero_cycle_length_is_an_error():
    with pytest.raises(ValueError, match="cycle length must be above 0"):
        end_of_life_years(analysis_period=30, service_life=0)
