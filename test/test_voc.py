"""Integrity tests for the Vehicle Operating Cost (VOC) calculation.

Covers only VOC: the per-vehicle models (IRC SP 30:2019), the WPI adjustment, the per-vehicle sums,
the IRC 106:1990 PCU, the congestion factors (IRC SP 30:2019 Tables 10 & 11), the
congestion-adjusted total (voc_per_km), and (lightly) the report tables.

Every expected value is recomputed here from the published formulas and coefficients,
written out again in this file (never by calling the function under test), so a changed
coefficient or formula in the engine breaks a test.

Run with:  PYTHONPATH=src python -m pytest test/test_voc.py -q -p no:cacheprovider
"""

import copy
import json
import math
import warnings

import pytest

from three_ps_lcca_core.core.road_user_cost.vehicle_operation_cost import core as voc_core
from three_ps_lcca_core.core.road_user_cost.vehicle_operation_cost import report as voc_report
from three_ps_lcca_core.core.road_user_cost.vehicle_operation_cost.vehicle_types import (
    bigCars, buses, hcv, lcv, mcv, smallCars, two_wheeler,
)
from three_ps_lcca_core.core.road_user_cost.vehicle_operation_cost.utils import (
    b_post_processor_for_VOC,
)
from three_ps_lcca_core.core.road_user_cost.vehicle_operation_cost.utils.c_wpi_adjustment import (
    VOCPostProcessor, calculate_total_cost,
)
from three_ps_lcca_core.core.road_user_cost.congestion import formulas as cf
from three_ps_lcca_core.core.road_user_cost.congestion.core import calculate_total_adjusted_costs
from three_ps_lcca_core.core.road_user_cost.congestion.get_total_volume import calculate_total_pcu

APPROX = dict(rel=1e-9, abs=1e-12)

VEHICLES = ["small_cars", "big_cars", "two_wheelers", "buses", "lcv", "hcv", "mcv"]
MODELS = {
    "small_cars": smallCars, "big_cars": bigCars, "two_wheelers": two_wheeler,
    "buses": buses, "lcv": lcv, "hcv": hcv, "mcv": mcv,
}

# Input lane type -> velocity class (carriagewayStandards)
LANE_CLASS = {
    "SL": "SL", "IL": "IL", "2L": "2L", "2L_1W": "4L", "3L_1W": "6L",
    "4L": "4L", "6L": "6L", "8L": "8L", "EW4": "EW", "EW6": "EW", "EW8": "EW",
}

# ---------------------------------------------------------------------------
# IRC SP 30:2019 Table C1, restated
# ---------------------------------------------------------------------------
NEW_VEHICLE_PRICE = {  # (ET, IT)
    "two_wheelers": (34209, 61235), "small_cars": (273728, 489972),
    "big_cars": (558599, 999892), "buses": (1647150, 2948400),
    "lcv": (449721, 805000), "hcv": (940531, 1683550), "mcv": (1415350, 2533475),
}
FUEL_PRICE = {  # (ET, IT), Rs/l or Rs/kg
    "petrol": (33.58, 79.92), "diesel": (30.51, 72.61), "engine_oil": (187.96, 384.39),
    "other_oil": (167.70, 338.78), "grease": (183.70, 390.90),
}
TYRE = {  # (ET price, IT price, wheels)
    "two_wheelers": (1355, 1668, 2), "big_cars": (2940, 4456, 4), "small_cars": (2940, 4456, 4),
    "buses": (13475, 17500, 6), "lcv": (5420, 8900, 6), "hcv": (13890, 20000, 10),
    "mcv": (13890, 20000, 14),
}
PETROL_SHARE = {  # petrol fraction; diesel = 1 - petrol
    "small_cars": 0.7, "big_cars": 0.3, "two_wheelers": 1.0, "buses": 0.0,
    "lcv": 0.0, "hcv": 0.0, "mcv": 0.0,
}

# ---------------------------------------------------------------------------
# Speed formulas (km/h), by vehicle and velocity class
# ---------------------------------------------------------------------------
SPEED = {
    "small_cars": {
        "SL": lambda RF, RG, W: 66.44 - 0.6922 * RF - 0.002874 * (RG - 2000),
        "IL": lambda RF, RG, W: 73.16 - 0.7298 * RF - 0.002231 * (RG - 2000),
        "2L": lambda RF, RG, W: 81.19 - 0.7892 * RF - 0.001891 * (RG - 2000),
        "4L": lambda RF, RG, W: 100.625 - 0.394 * RF - 0.00330 * RG,
        "6L": lambda RF, RG, W: 101.065 - 0.386 * RF - 0.00323 * RG,
        "8L": lambda RF, RG, W: 103.517 - 0.386 * RF - 0.00323 * RG,
        "EW": lambda RF, RG, W: 93.71 - 0.386 * RF - 0.00323 * RG + 0.701 * W,
    },
    "big_cars": {
        "SL": lambda RF, RG, W: 67.04 - 0.6984 * RF - 0.002956 * (RG - 2000),
        "IL": lambda RF, RG, W: 73.82 - 0.7364 * RF - 0.002251 * (RG - 2000),
        "2L": lambda RF, RG, W: 81.92 - 0.7963 * RF - 0.001915 * (RG - 2000),
        "4L": lambda RF, RG, W: 100.625 - 0.394 * RF - 0.00330 * RG,
        "6L": lambda RF, RG, W: 104.159 - 0.398 * RF - 0.00333 * RG,
        "8L": lambda RF, RG, W: 107.743 - 0.402 * RF - 0.00337 * RG,
        "EW": lambda RF, RG, W: 97.53 - 0.402 * RF - 0.00337 * RG + 0.729 * W,
    },
    "two_wheelers": {
        "SL": lambda RF, RG, W: 52.91 - 0.6922 * RF - 0.002874 * (RG - 2000),
        "IL": lambda RF, RG, W: 58.86 - 0.7298 * RF - 0.002231 * (RG - 2000),
        "2L": lambda RF, RG, W: 59.71 - 0.7892 * RF - 0.001891 * (RG - 2000),
        "4L": lambda RF, RG, W: 78.57 - 0.7235 * RF - 0.001729 * RG,
        "6L": lambda RF, RG, W: 81.35 - 0.7235 * RF - 0.001729 * RG,
        "8L": lambda RF, RG, W: 82.73 - 0.7235 * RF - 0.001729 * RG,
        "EW": lambda RF, RG, W: 77.19 - 0.7235 * RF - 0.001729 * RG + 0.396 * W,
    },
    "buses": {
        "SL": lambda RF, RG, W: 47.25 - 0.3698 * RF - 0.00165 * (RG - 2000),
        "IL": lambda RF, RG, W: 52.65 - 0.4031 * RF - 0.00123 * (RG - 2000),
        "2L": lambda RF, RG, W: 54.23 - 0.4111 * RF - 0.00098 * (RG - 2000),
        "4L": lambda RF, RG, W: 75.43 - 0.214 * RF - 0.00198 * RG,
        "6L": lambda RF, RG, W: 77.58 - 0.214 * RF - 0.00198 * RG,
        "8L": lambda RF, RG, W: 79.73 - 0.214 * RF - 0.00198 * RG,
        "EW": lambda RF, RG, W: 71.13 - 0.214 * RF - 0.00198 * RG + 0.614 * W,
    },
    "lcv": {
        "SL": lambda RF, RG, W: 49.87 - 0.4447 * RF - 0.00088 * (RG - 2000),
        "IL": lambda RF, RG, W: 53.70 - 0.4788 * RF - 0.00095 * (RG - 2000),
        "2L": lambda RF, RG, W: 57.41 - 0.5119 * RF - 0.00102 * (RG - 2000),
        "4L": lambda RF, RG, W: 74.897 - 0.163 * RF - 0.0031 * RG,
        "6L": lambda RF, RG, W: 77.036 - 0.163 * RF - 0.0031 * RG,
        "8L": lambda RF, RG, W: 79.174 - 0.163 * RF - 0.0031 * RG,
        "EW": lambda RF, RG, W: 70.620 - 0.163 * RF - 0.0031 * RG + 0.611 * W,
    },
    "hcv": {
        "SL": lambda RF, RG, W: 48.29 - 0.4306 * RF - 0.00086 * (RG - 2000),
        "IL": lambda RF, RG, W: 53.12 - 0.4736 * RF - 0.00094 * (RG - 2000),
        "2L": lambda RF, RG, W: 56.52 - 0.5040 * RF - 0.00100 * (RG - 2000),
        "4L": lambda RF, RG, W: 75.15 - 0.6487 * RF - 0.001285 * RG,
        "6L": lambda RF, RG, W: 77.17 - 0.6487 * RF - 0.001285 * RG,
        "8L": lambda RF, RG, W: 79.19 - 0.6487 * RF - 0.001285 * RG,
        "EW": lambda RF, RG, W: 71.11 - 0.6487 * RF - 0.001285 * RG + 0.577 * W,
    },
    "mcv": {
        "SL": lambda RF, RG, W: 38.27 - 0.3412 * RF - 0.00068 * (RG - 2000),
        "IL": lambda RF, RG, W: 42.01 - 0.3753 * RF - 0.00074 * (RG - 2000),
        "2L": lambda RF, RG, W: 44.79 - 0.3994 * RF - 0.00079 * (RG - 2000),
        "4L": lambda RF, RG, W: 74.16 - 0.6405 * RF - 0.00128 * RG,
        "6L": lambda RF, RG, W: 76.60 - 0.6405 * RF - 0.00128 * RG,
        "8L": lambda RF, RG, W: 79.03 - 0.6405 * RF - 0.00128 * RG,
        "EW": lambda RF, RG, W: 69.29 - 0.6405 * RF - 0.00128 * RG + 0.696 * W,
    },
}


# ---------------------------------------------------------------------------
# Expected model outputs (before WPI). SP and ML are returned in Rs/km (raw paise / 100).
# ---------------------------------------------------------------------------
def expected_model(vt, cls, W, RG, RS, FL, pwr=None):
    RF = RS + FL
    V = SPEED[vt][cls](RF, RG, W)
    np_et, np_it = NEW_VEHICLE_PRICE[vt]
    e = {"V": V}

    if vt in ("small_cars", "big_cars"):
        e["petrol"] = 30 + 844.085 / V + 0.003 * V**2 + 0.001 * RG + 0.3414 * RS - 0.2225 * FL
        e["diesel"] = 35 + 983.503 / V + 0.003 * V**2 + 0.002 * RG + 0.339 * RS - 0.4785 * FL
        k = (0.0075 if vt == "small_cars" else 0.0045) * (RG - 2000) * 1e-5
        sp_et, sp_it = k * np_et, k * np_it
        e["ML"] = 1.79934 * sp_et / 100
        e["TL"] = 68771 - 147.9 * RF - 26.72 * (RG / W)
        e["EOL"] = 1.8807 + 0.036615 * RF + 0.000578 * (RG / W)
        e["OL"] = 1.631 + 0.05167 * RF + 0.001867 * (RG / W)
        e["G"] = 2.816 + 0.2007 * RF
        UPD = (6.7127 if vt == "small_cars" else 6.7378) * V
        e["FXC_ET"], e["FXC_IT"] = 395.65 / UPD, 400.61 / UPD
        e["DC_ET"], e["DC_IT"] = 42.83 / UPD, 76.68 / UPD
        if cls in ("SL", "IL"):
            e["PT"] = 244.07 / V
        elif cls == "2L":
            e["PT"] = 328.06 / V
        elif vt == "small_cars" and cls in ("4L", "6L", "8L"):
            e["PT"] = 498.65 / V
        else:  # small cars EW; big cars 4L/6L/8L/EW
            e["PT"] = 721.73 / V
        e["crew"], e["CHC"] = 0.0, 0.0

    elif vt == "two_wheelers":
        e["petrol"] = 2.704 + 439.656 / V + 0.00349 * V**2 + 0.000157 * RG + 0.3642 * RS - 0.2709 * FL
        e["diesel"] = 0.0
        k = max(0.0, (-55.879 + 0.024 * RG) * 1e-5)  # clamped at 0
        sp_et, sp_it = k * np_et, k * np_it
        e["ML"] = 0.5498 * sp_et / 100
        e["TL"] = 47340 - 101.8 * RF - 18.39 * (RG / W)
        e["EOL"] = 0.405 + 0.007899 * RF + 0.000125 * (RG / W)
        e["OL"], e["G"] = 0.0, 0.0
        UPD = 2.119 * V
        e["FXC_ET"], e["FXC_IT"] = 24.32 / UPD, 24.86 / UPD
        e["DC_ET"], e["DC_IT"] = 4.26 / UPD, 5.85 / UPD
        e["PT"] = {"SL": 49.28, "IL": 49.28, "2L": 70.29}.get(cls, 70.77) / V
        e["crew"], e["CHC"] = 0.0, 0.0

    elif vt == "buses":
        e["petrol"] = 0.0
        e["diesel"] = 34.23 + 4054.42 / V + 0.02149 * V**2 + 0.001246 * RG + 3.4557 * RS - 1.8454 * FL
        sp_et = math.exp(-9.7871 + 0.007373 * RF + 0.0000723 * RG + 1.925 / W) * np_et
        sp_it = math.exp(-10.1126 + 0.007373 * RF + 0.0000723 * RG + 1.925 / W) * np_it
        e["ML"] = 1.1781 * sp_et / 100
        e["TL"] = 38519 - 389.52 * RF - 1.32 * RG + 983.829 * W
        e["EOL"] = 0.4303 + 0.001494 * RF + 0.0007885 * (RG / W)
        e["OL"] = 3.3201 + 0.002889 * RF + 0.0008217 * RG - 0.3295 * W
        e["G"] = 4.992 + 0.03376 * RF + 0.3634 * W
        UPD = 22.7134 + 12.2569 * V
        e["FXC_ET"], e["FXC_IT"] = 772.89 / UPD, 1415.09 / UPD
        e["DC_ET"], e["DC_IT"] = 221.00 / UPD, 355.71 / UPD
        e["PT"] = {"SL": 7297.63, "IL": 7297.63, "2L": 15509.80, "4L": 23721.98,
                   "6L": 23721.98, "8L": 23721.98, "EW": 28385.28}[cls] / UPD
        e["crew"] = 3775.3 / UPD
        e["CHC"] = 0.0

    elif vt == "lcv":
        e["petrol"] = 0.0
        e["diesel"] = 22.504 + 1708.244 / V + 0.02591 * V**2 + 0.001612 * RG + 5.6863 * RS - 0.8744 * FL
        k = math.exp(-10.5615 + 0.000141 * RG + 3.493 / W)
        sp_et, sp_it = k * np_et, k * np_it
        e["ML"] = 0.85773 * sp_it / 100  # LCV model uses the IT spare-parts value
        e["TL"] = 22382 + 3817 * W - 375.3 * RF - 1.037 * RG
        e["EOL"] = 0.80679 + 0.019496 * RF + 0.0001297 * (RG / W)
        e["OL"] = 2.0415 + 0.0001058 * RG
        e["G"] = 0.3661 + 0.0283 * RF + 0.000251 * RG
        UPD = 28.807 + 2.1836 * V
        e["FXC_ET"], e["FXC_IT"] = 723.80 / UPD, 829.56 / UPD
        e["DC_ET"], e["DC_IT"] = 120.90 / UPD, 173.51 / UPD
        e["PT"] = 0.0
        e["crew"] = 900 / UPD
        e["CHC"] = {"SL": 64.71, "IL": 64.71, "2L": 71.35}.get(cls, 149.12) / UPD

    elif vt == "hcv":
        e["petrol"] = 0.0
        e["diesel"] = (50 + 8049.955 / V + 0.012 * V**2 + 0.005 * RG + 4.565 * RS
                       - 4.904 * FL - 7.285 * pwr)
        k = math.exp(-9.492638 + 0.0001413 * RG + 3.493 / W)
        sp_et, sp_it = k * np_et, k * np_it
        e["ML"] = 0.7912 * sp_et / 100
        e["TL"] = 24662 + 4205 * W - 413.6 * RF - 1.142 * RG
        e["EOL"] = 1.0277 + 0.02495 * RF + 0.0001782 * (RG / W)
        e["OL"] = 5.1037 + 0.0002646 * RG
        e["G"] = 0.9153 + 0.0707 * RF + 0.000627 * RG
        UPD = 55.6719 + 4.22 * V
        e["FXC_ET"], e["FXC_IT"] = 924.28 / UPD, 1056.82 / UPD
        e["DC_ET"], e["DC_IT"] = 154.84 / UPD, 256.80 / UPD
        e["PT"] = 0.0
        e["crew"] = 1500 / UPD
        e["CHC"] = {"SL": 182.79, "IL": 182.79, "2L": 218.75}.get(cls, 1084.14) / UPD

    elif vt == "mcv":
        e["petrol"] = 0.0
        e["diesel"] = (90 + 14489.919 / V + 0.0216 * V**2 + 0.01 * RG + 8.217 * RS
                       - 8.8272 * FL - 13.113 * pwr)
        k = math.exp(-9.492638 + 0.0001413 * RG + 3.493 / W)
        sp_et, sp_it = k * np_et, k * np_it
        e["ML"] = 0.7912 * sp_et / 100
        e["TL"] = 23726 + 4046 * W - 398 * RF - 1.0099 * RG
        e["EOL"] = 1.3826 + 0.03348 * RF + 0.002319 * (RG / W)
        e["OL"] = 5.1037 + 0.0002646 * RG
        e["G"] = 0.9153 + 0.0707 * RF + 0.000627 * RG
        UPD = 77.7233 + 5.8915 * V
        e["FXC_ET"], e["FXC_IT"] = 1238.26 / UPD, 1479.30 / UPD
        e["DC_ET"], e["DC_IT"] = 238.54 / UPD, 425.84 / UPD
        e["PT"] = 0.0
        e["crew"] = 1800 / UPD
        e["CHC"] = {"SL": 0.0, "IL": 0.0, "2L": 409.28}.get(cls, 1707.37) / UPD

    e["SP_ET"], e["SP_IT"] = sp_et / 100, sp_it / 100  # paise/km -> Rs/km
    e["UPD"] = UPD
    return e


# ---------------------------------------------------------------------------
# WPI: distinct multipliers per cost key and per vehicle, so a swapped key is caught.
# deluxe_buses gets absurd values: the bus model must use ordinary_buses only.
# ---------------------------------------------------------------------------
WPI_KEYS = {
    "petrol": 1.50, "diesel": 1.25, "engine_oil": 1.10, "other_oil": 1.20, "grease": 1.30,
    "tyre_cost": 1.05, "spare_parts": 1.15, "fixed_depreciation": 1.35,
    "commodity_holding_cost": 1.45, "passenger_cost": 1.55, "crew_cost": 1.65,
}
WPI_SCALE = {
    "small_cars": 1.00, "big_cars": 1.01, "two_wheelers": 1.02, "ordinary_buses": 1.03,
    "deluxe_buses": 9.00, "lcv": 1.04, "hcv": 1.05, "mcv": 1.06,
}
WPI = {"year": 2024, "WPI": {v: {k: b * s for k, b in WPI_KEYS.items()} for v, s in WPI_SCALE.items()}}


def w(vt, key):
    """WPI multiplier used for a model vehicle (buses read the ordinary_buses entry)."""
    return WPI["WPI"]["ordinary_buses" if vt == "buses" else vt][key]


def expected_adjusted(vt, e):
    """WPI-adjusted components in Rs/km/veh as {component: (IT, ET)}."""
    t_et, t_it, wheels = TYRE[vt]
    p = PETROL_SHARE[vt]
    d = 1 - p
    adj = {
        # tyre = price x wheels / tyre life, x tyre WPI
        "tyre_cost": (t_it * wheels / e["TL"] * w(vt, "tyre_cost"),
                      t_et * wheels / e["TL"] * w(vt, "tyre_cost")),
        # fuel = ratio-weighted (consumption x price / 1000) x own fuel WPI
        "fuel_cost": (
            p * e["petrol"] * FUEL_PRICE["petrol"][1] / 1000 * w(vt, "petrol")
            + d * e["diesel"] * FUEL_PRICE["diesel"][1] / 1000 * w(vt, "diesel"),
            p * e["petrol"] * FUEL_PRICE["petrol"][0] / 1000 * w(vt, "petrol")
            + d * e["diesel"] * FUEL_PRICE["diesel"][0] / 1000 * w(vt, "diesel"),
        ),
        "engine_oil": (e["EOL"] * FUEL_PRICE["engine_oil"][1] / 1000 * w(vt, "engine_oil"),
                       e["EOL"] * FUEL_PRICE["engine_oil"][0] / 1000 * w(vt, "engine_oil")),
        "other_oil": (e["OL"] * FUEL_PRICE["other_oil"][1] / 10000 * w(vt, "other_oil"),
                      e["OL"] * FUEL_PRICE["other_oil"][0] / 10000 * w(vt, "other_oil")),
        "grease": (e["G"] * FUEL_PRICE["grease"][1] / 10000 * w(vt, "grease"),
                   e["G"] * FUEL_PRICE["grease"][0] / 10000 * w(vt, "grease")),
        "spare_parts": (e["SP_IT"] * w(vt, "spare_parts"), e["SP_ET"] * w(vt, "spare_parts")),
        # maintenance labour: one base for IT and ET, spare-parts WPI
        "maintenance_labour": (e["ML"] * w(vt, "spare_parts"), e["ML"] * w(vt, "spare_parts")),
    }
    time = {
        "fixed_cost": (e["FXC_IT"] * w(vt, "fixed_depreciation"), e["FXC_ET"] * w(vt, "fixed_depreciation")),
        "depreciation_cost": (e["DC_IT"] * w(vt, "fixed_depreciation"), e["DC_ET"] * w(vt, "fixed_depreciation")),
        "crew_cost": (e["crew"] * w(vt, "crew_cost"),) * 2,
        "passenger_time_cost": (e["PT"] * w(vt, "passenger_cost"),) * 2,
        "commodity_holding_cost": (e["CHC"] * w(vt, "commodity_holding_cost"),) * 2,
    }
    return adj, time


def expected_summary(vt, e):
    """Per-vehicle WPI-adjusted (Dist_IT, Dist_ET, Time_IT, Time_ET)."""
    dist, time = expected_adjusted(vt, e)
    return (sum(v[0] for v in dist.values()), sum(v[1] for v in dist.values()),
            sum(v[0] for v in time.values()), sum(v[1] for v in time.values()))


def model_input(vt, lane, W, RG, RS, FL, pwr=None):
    return {
        "vehicle_type": vt, "carriageway_width": W, "rg_roughness_factor": RG,
        "fl_fall_factor": FL, "rs_rise_factor": RS, "lane_type": lane,
        "rf_rise_and_fall_factor": RS + FL, "power_weight_ratio_pwr": pwr,
    }


def traffic_input(adt, lane="2L", W=7.0, RG=3000, RS=2.0, FL=1.0, pwr=8.0,
                  peak=(0.10, 0.10), capacity=1900, free_flow=False):
    vehicle_data = {}
    for vt in ["small_cars", "big_cars", "two_wheelers", "ordinary_buses", "deluxe_buses",
               "lcv", "mcv", "hcv"]:
        vehicle_data[vt] = {"vehicles_per_day": adt.get(vt, 0)}
        if vt in ("mcv", "hcv"):
            vehicle_data[vt]["power_weight_ratio"] = pwr
    return {
        "vehicle_data": vehicle_data,
        "road_and_detour": {
            "alternate_road_lane_type": lane, "carriage_width_in_m": W,
            "road_roughness_mm_per_km": RG, "road_rise_m_per_km": RS, "road_fall_m_per_km": FL,
            "additional_reroute_distance_km": 0.175, "additional_travel_time_min": 0.5,
            "peak_hour_traffic_fraction_per_hour": list(peak), "hourly_capacity": capacity,
            "force_free_flow_off_peak": free_flow,
        },
    }


# Roads used for the model tests: (input lane, W, RG, RS, FL)
ROADS = {
    "2L_rough": ("2L", 7.0, 3000, 2.0, 1.0),
    "EW6_wide": ("EW6", 11.0, 2500, 1.5, 0.5),
    "SL_hilly": ("SL", 3.75, 4000, 3.0, 2.0),
    "4L_smooth": ("4L", 7.0, 2200, 0.0, 0.0),
    "IL": ("IL", 5.5, 2800, 1.0, 1.0),
    "3L_1W": ("3L_1W", 10.5, 2600, 0.5, 0.5),
    "8L": ("8L", 14.0, 2400, 1.0, 0.0),
}
PWR = 8.0


# ===========================================================================
# 1. Vehicle models (compute_voc)
# ===========================================================================
@pytest.mark.parametrize("vt", VEHICLES)
@pytest.mark.parametrize("lane", list(LANE_CLASS))
def test_speed_every_lane_type(vt, lane):
    W, RG, RS, FL = 9.0, 2700, 1.2, 0.8  # RF = 2.0
    out = MODELS[vt].compute_voc(model_input(vt, lane, W, RG, RS, FL, PWR))
    expected = SPEED[vt][LANE_CLASS[lane]](RS + FL, RG, W)
    assert out["mapped_lane_type"] == LANE_CLASS[lane]
    assert out["lane_type"] == lane
    assert out["velocity"]["value"] == pytest.approx(expected, **APPROX)


@pytest.mark.parametrize("vt", VEHICLES)
@pytest.mark.parametrize("road", list(ROADS))
def test_model_components(vt, road):
    lane, W, RG, RS, FL = ROADS[road]
    out = MODELS[vt].compute_voc(model_input(vt, lane, W, RG, RS, FL, PWR))
    e = expected_model(vt, LANE_CLASS[lane], W, RG, RS, FL, PWR)
    s = out["VOC_summary"]
    dist, time = s["distance_related"], s["time_related"]

    got = {
        "V": out["velocity"]["value"],
        "petrol": dist["fuel_consumption"]["petrol"], "diesel": dist["fuel_consumption"]["diesel"],
        "SP_ET": dist["spare_parts"]["ET"], "SP_IT": dist["spare_parts"]["IT"],
        "ML": dist["maintenance_labour"]["value"], "TL": dist["tyre_life"]["value"],
        "EOL": dist["engine_oil"]["value"], "OL": dist["other_oil"]["value"],
        "G": dist["grease"]["value"],
        "FXC_ET": time["fixed_cost"]["ET"], "FXC_IT": time["fixed_cost"]["IT"],
        "DC_ET": time["depreciation_cost"]["ET"], "DC_IT": time["depreciation_cost"]["IT"],
        "PT": time["passenger_time_cost"]["value"], "crew": time["crew_cost"]["value"],
        "CHC": time["commodity_holding_cost"]["value"], "UPD": s["utilisation"]["value"],
    }
    assert set(got) == set(e)
    for k in e:
        assert got[k] == pytest.approx(e[k], **APPROX), k


def test_small_cars_2l_spot_values():
    """One fully literal walk-through: small cars, 2L, W=7, RG=3000, RS=2, FL=1 (RF=3)."""
    out = smallCars.compute_voc(model_input("small_cars", "2L", 7.0, 3000, 2.0, 1.0))
    V = 81.19 - 0.7892 * 3 - 0.001891 * 1000                     # 81.19 - 2.3676 - 1.891 = 76.9314
    assert V == pytest.approx(76.9314)
    assert out["velocity"]["value"] == pytest.approx(V)
    d = out["VOC_summary"]["distance_related"]
    # SP (paise/km) = 0.0075 * 1000 * 1e-5 * 273728 = 20.5296 -> 0.205296 Rs/km
    assert d["spare_parts"]["ET"] == pytest.approx(0.205296)
    assert d["spare_parts"]["IT"] == pytest.approx(0.0075 * 1000e-5 * 489972 / 100)
    assert d["maintenance_labour"]["value"] == pytest.approx(1.79934 * 20.5296 / 100)
    assert d["tyre_life"]["value"] == pytest.approx(68771 - 443.7 - 26.72 * 3000 / 7)
    assert d["grease"]["value"] == pytest.approx(2.816 + 0.6021)
    t = out["VOC_summary"]["time_related"]
    assert t["passenger_time_cost"]["value"] == pytest.approx(328.06 / V)
    assert t["fixed_cost"]["IT"] == pytest.approx(400.61 / (6.7127 * V))


@pytest.mark.parametrize("vt, module", [
    ("small_cars", bigCars), ("big_cars", smallCars), ("hcv", two_wheeler),
    ("lcv", buses), ("buses", lcv), ("mcv", hcv), ("hcv", mcv),
])
def test_model_rejects_wrong_vehicle_type(vt, module):
    with pytest.raises(NotImplementedError):
        module.compute_voc(model_input(vt, "2L", 7.0, 3000, 1.0, 1.0, PWR))


@pytest.mark.parametrize("module", [hcv, mcv])
def test_hcv_mcv_require_power_weight_ratio(module):
    vt = "hcv" if module is hcv else "mcv"
    with pytest.raises(ValueError):
        module.compute_voc(model_input(vt, "2L", 7.0, 3000, 1.0, 1.0, None))


@pytest.mark.parametrize("module", [smallCars, bigCars])
def test_car_spare_parts_floored_at_zero(module):
    # RG < 2000 makes the (RG - 2000) spare-parts term negative; it is floored at 0, so no warning
    vt = "small_cars" if module is smallCars else "big_cars"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out = module.compute_voc(model_input(vt, "2L", 7.0, 1500, 0.0, 0.0))
    distance = out["VOC_summary"]["distance_related"]
    assert distance["spare_parts"]["ET"] == 0 and distance["spare_parts"]["IT"] == 0
    assert distance["maintenance_labour"]["value"] == 0


@pytest.mark.parametrize("RG", [1000, 2000, 2328])
def test_two_wheeler_spare_parts_floored_at_zero(RG):
    # (-55.879 + 0.024*RG) < 0 for RG < ~2328.3 -> spare parts and labour are 0, not negative
    dist = two_wheeler.compute_voc(model_input("two_wheelers", "2L", 7.0, RG, 0.0, 0.0))["VOC_summary"]["distance_related"]
    assert dist["spare_parts"]["ET"] == 0.0
    assert dist["spare_parts"]["IT"] == 0.0
    assert dist["maintenance_labour"]["value"] == 0.0


# ===========================================================================
# 2. WPI adjustment (VOCPostProcessor) on a hand-made raw model output
# ===========================================================================
RAW = {
    "petrol": 60.0, "diesel": 80.0, "SP_ET": 0.40, "SP_IT": 0.70, "ML": 0.72, "TL": 40000.0,
    "EOL": 2.0, "OL": 3.0, "G": 4.0, "FXC_ET": 1.0, "FXC_IT": 1.2, "DC_ET": 0.5, "DC_IT": 0.8,
    "PT": 2.0, "crew": 0.3, "CHC": 0.4,
}


def raw_model_output(x=RAW):
    return {"VOC_summary": {
        "distance_related": {
            "fuel_consumption": {"petrol": x["petrol"], "diesel": x["diesel"]},
            "spare_parts": {"ET": x["SP_ET"], "IT": x["SP_IT"]},
            "maintenance_labour": {"value": x["ML"]},
            "tyre_life": {"value": x["TL"]},
            "engine_oil": {"value": x["EOL"]},
            "other_oil": {"value": x["OL"]},
            "grease": {"value": x["G"]},
        },
        "time_related": {
            "fixed_cost": {"ET": x["FXC_ET"], "IT": x["FXC_IT"]},
            "depreciation_cost": {"ET": x["DC_ET"], "IT": x["DC_IT"]},
            "passenger_time_cost": {"value": x["PT"]},
            "crew_cost": {"value": x["crew"]},
            "commodity_holding_cost": {"value": x["CHC"]},
        },
    }}


def test_wpi_adjustment_small_cars_literal():
    """Literal arithmetic for small cars (WPI scale 1.0)."""
    adj = VOCPostProcessor(WPI).process({"small_cars": raw_model_output()})
    dc, tc = adj["distanceCost"]["small_cars"], adj["timeCost"]["small_cars"]
    # tyre: 4456*4/40000 = 0.4456 (IT); 2940*4/40000 = 0.294 (ET); x 1.05
    assert dc["tyre_cost"]["IT"] == pytest.approx(0.4456 * 1.05)
    assert dc["tyre_cost"]["ET"] == pytest.approx(0.294 * 1.05)
    # fuel IT: 0.7*(60*79.92/1000)*1.50 + 0.3*(80*72.61/1000)*1.25 = 0.7*4.7952*1.5 + 0.3*5.8088*1.25
    assert dc["fuel_cost"]["IT"] == pytest.approx(0.7 * 4.7952 * 1.5 + 0.3 * 5.8088 * 1.25)
    # fuel ET: 0.7*(60*33.58/1000)*1.5 + 0.3*(80*30.51/1000)*1.25
    assert dc["fuel_cost"]["ET"] == pytest.approx(0.7 * 2.0148 * 1.5 + 0.3 * 2.4408 * 1.25)
    assert dc["engine_oil"]["IT"] == pytest.approx(2.0 * 384.39 / 1000 * 1.10)
    assert dc["engine_oil"]["ET"] == pytest.approx(2.0 * 187.96 / 1000 * 1.10)
    assert dc["other_oil"]["IT"] == pytest.approx(3.0 * 338.78 / 10000 * 1.20)
    assert dc["other_oil"]["ET"] == pytest.approx(3.0 * 167.70 / 10000 * 1.20)
    assert dc["grease"]["IT"] == pytest.approx(4.0 * 390.90 / 10000 * 1.30)
    assert dc["grease"]["ET"] == pytest.approx(4.0 * 183.70 / 10000 * 1.30)
    assert dc["spare_parts"]["IT"] == pytest.approx(0.70 * 1.15)
    assert dc["spare_parts"]["ET"] == pytest.approx(0.40 * 1.15)
    assert dc["maintenance_labour"]["value"] == pytest.approx(0.72 * 1.15)
    assert tc["fixed_cost"]["IT"] == pytest.approx(1.2 * 1.35)
    assert tc["fixed_cost"]["ET"] == pytest.approx(1.0 * 1.35)
    assert tc["depreciation_cost"]["IT"] == pytest.approx(0.8 * 1.35)
    assert tc["depreciation_cost"]["ET"] == pytest.approx(0.5 * 1.35)
    assert tc["passenger_time_cost"]["value"] == pytest.approx(2.0 * 1.55)
    assert tc["crew_cost"]["value"] == pytest.approx(0.3 * 1.65)
    assert tc["commodity_holding_cost"]["value"] == pytest.approx(0.4 * 1.45)


@pytest.mark.parametrize("vt", VEHICLES)
def test_wpi_adjustment_every_vehicle(vt):
    adj = VOCPostProcessor(WPI).process({vt: raw_model_output()})
    dist_e, time_e = expected_adjusted(vt, RAW)
    dc, tc = adj["distanceCost"][vt], adj["timeCost"][vt]
    for comp, (it, et) in dist_e.items():
        got = dc[comp]
        assert got.get("IT", got.get("value")) == pytest.approx(it, **APPROX), comp
        assert got.get("ET", got.get("value")) == pytest.approx(et, **APPROX), comp
    for comp, (it, et) in time_e.items():
        got = tc[comp]
        assert got.get("IT", got.get("value")) == pytest.approx(it, **APPROX), comp
        assert got.get("ET", got.get("value")) == pytest.approx(et, **APPROX), comp
    # total_time_cost inside the adjusted block = sum of the 5 time components
    assert tc["total_time_cost"]["IT"] == pytest.approx(sum(v[0] for v in time_e.values()), **APPROX)
    assert tc["total_time_cost"]["ET"] == pytest.approx(sum(v[1] for v in time_e.values()), **APPROX)


def test_wpi_buses_use_ordinary_bus_wpi_not_deluxe():
    adj = VOCPostProcessor(WPI).process({"buses": raw_model_output()})
    # diesel-only fuel: 80 * 72.61 / 1000 * (1.25 * 1.03)
    assert adj["distanceCost"]["buses"]["fuel_cost"]["IT"] == pytest.approx(80 * 72.61 / 1000 * 1.25 * 1.03)
    # tyre: 17500 * 6 / 40000 * (1.05 * 1.03)
    assert adj["distanceCost"]["buses"]["tyre_cost"]["IT"] == pytest.approx(17500 * 6 / 40000 * 1.05 * 1.03)


def test_wpi_debugger_records_bases():
    adj = VOCPostProcessor(WPI).process({"small_cars": raw_model_output()})
    dbg = adj["distanceCost"]["small_cars"]["fuel_cost"]["WPI_Debugger"]
    assert dbg["base_it"] == pytest.approx(0.7 * 4.7952 + 0.3 * 5.8088)
    assert dbg["base_et"] == pytest.approx(0.7 * 2.0148 + 0.3 * 2.4408)
    assert dbg["petrol_ratio"] == 0.7 and dbg["diesel_ratio"] == pytest.approx(0.3)
    ml = adj["distanceCost"]["small_cars"]["maintenance_labour"]["WPI_Debugger"]
    assert ml == {"base": 0.72, "multiplier": pytest.approx(1.15),
                  "path": "WPI['small_cars']['spare_parts'] (maintenance_labour)"}


@pytest.mark.parametrize("mutate", [
    lambda d: d.pop("WPI"),
    lambda d: d["WPI"].pop("small_cars"),
    lambda d: d["WPI"]["small_cars"].pop("grease"),
    lambda d: d["WPI"]["small_cars"].__setitem__("petrol", "1.5"),
    lambda d: d["WPI"]["small_cars"].__setitem__("spare_parts", None),
], ids=["no_root", "no_vehicle", "no_key", "non_numeric", "none"])
def test_wpi_invalid_raises(mutate):
    bad = copy.deepcopy(WPI)
    mutate(bad)
    with pytest.raises(ValueError):
        VOCPostProcessor(bad).process({"small_cars": raw_model_output()})


def test_wpi_skips_vehicles_not_in_model_output():
    adj = VOCPostProcessor(WPI).process({"hcv": raw_model_output()})
    assert list(adj["distanceCost"]) == ["hcv"] and list(adj["timeCost"]) == ["hcv"]


# ===========================================================================
# 3. Totals
# ===========================================================================
@pytest.mark.parametrize("vt", VEHICLES)
def test_summary_totals_are_component_sums(vt):
    summary = b_post_processor_for_VOC.post_process({vt: raw_model_output()}, WPI)
    d_it, d_et, t_it, t_et = expected_summary(vt, RAW)
    assert summary["distanceCost"][vt] == {"IT": pytest.approx(d_it, **APPROX), "ET": pytest.approx(d_et, **APPROX)}
    assert summary["timeCost"][vt] == {"IT": pytest.approx(t_it, **APPROX), "ET": pytest.approx(t_et, **APPROX)}
    assert summary["distanceCost"]["units"] == "Rs/km/veh"


def test_calculate_total_cost_ignores_debugger_and_total_entries():
    data = {"distanceCost": {"x": {"a": {"IT": 1.0, "ET": 0.5}, "b": {"value": 2.0},
                                   "WPI_Debugger": {"IT": 99}}},
            "timeCost": {"x": {"c": {"value": 3.0}, "total_time_cost": {"IT": 99, "ET": 99}}}}
    out = calculate_total_cost(data)
    assert out["distanceCost"]["x"] == {"IT": 3.0, "ET": 2.5}
    assert out["timeCost"]["x"] == {"IT": 3.0, "ET": 3.0}


# ===========================================================================
# 4. VOC.main end to end (normalise -> models -> WPI)
# ===========================================================================
ALL_ADT = {"small_cars": 5000, "big_cars": 2000, "two_wheelers": 3000, "ordinary_buses": 300,
           "deluxe_buses": 200, "lcv": 600, "hcv": 400, "mcv": 100}


@pytest.mark.parametrize("road", ["2L_rough", "EW6_wide", "SL_hilly", "4L_smooth"])
def test_voc_main_matches_hand_computation(road):
    lane, W, RG, RS, FL = ROADS[road]
    ti = traffic_input(ALL_ADT, lane, W, RG, RS, FL)
    summary = voc_core.main(ti, WPI)

    for vt in ("small_cars", "big_cars", "two_wheelers", "buses", "lcv", "hcv", "mcv"):
        e = expected_model(vt, LANE_CLASS[lane], W, RG, RS, FL, PWR)
        d_it, d_et, t_it, t_et = expected_summary(vt, e)
        assert summary["distanceCost"][vt]["IT"] == pytest.approx(d_it, **APPROX), vt
        assert summary["distanceCost"][vt]["ET"] == pytest.approx(d_et, **APPROX), vt
        assert summary["timeCost"][vt]["IT"] == pytest.approx(t_it, **APPROX), vt
        assert summary["timeCost"][vt]["ET"] == pytest.approx(t_et, **APPROX), vt


def test_voc_main_skips_zero_adt_and_uses_per_vehicle_pwr():
    ti = traffic_input({"small_cars": 100, "hcv": 10})
    ti["vehicle_data"]["hcv"]["power_weight_ratio"] = 12.0
    ti["vehicle_data"]["mcv"]["power_weight_ratio"] = 3.0
    summary = voc_core.main(ti, WPI)
    assert set(summary["distanceCost"]) == {"small_cars", "hcv", "units"}
    e = expected_model("hcv", "2L", 7.0, 3000, 2.0, 1.0, pwr=12.0)
    assert summary["distanceCost"]["hcv"]["IT"] == pytest.approx(expected_summary("hcv", e)[0], **APPROX)


def test_voc_main_buses_combined_from_ordinary_and_deluxe():
    ti = traffic_input({"ordinary_buses": 0, "deluxe_buses": 50})
    summary = voc_core.main(ti, WPI)
    assert set(summary["distanceCost"]) == {"buses", "units"}
    e = expected_model("buses", "2L", 7.0, 3000, 2.0, 1.0)
    d_it, d_et, t_it, t_et = expected_summary("buses", e)
    assert summary["distanceCost"]["buses"]["ET"] == pytest.approx(d_et, **APPROX)
    assert summary["timeCost"]["buses"]["ET"] == pytest.approx(t_et, **APPROX)


def test_voc_main_example_input_runs():
    from fixed_inputs.Input import Input
    from fixed_inputs.wpi import wpi
    ti = copy.deepcopy(Input["traffic_and_road_data"])
    summary = voc_core.main(ti, wpi)
    assert "mcv" not in summary["distanceCost"]  # example has mcv ADT 0
    # example road: 2L, W=8, RG=2000, flat -> small-car spare parts are exactly 0
    e = expected_model("small_cars", "2L", 8, 2000, 0, 0)
    assert e["SP_ET"] == 0.0
    assert summary["distanceCost"]["small_cars"]["ET"] > 0


# ===========================================================================
# 5. PCU (IRC 106:1990)
# ===========================================================================
PCU_TABLE = {"two_wheelers": (0.5, 0.75), "small_cars": (1.0, 1.0), "big_cars": (1.0, 1.0),
             "lcv": (1.4, 2.0), "mcv": (2.2, 3.7), "hcv": (2.2, 3.7),
             "ordinary_buses": (2.2, 3.7), "deluxe_buses": (2.2, 3.7)}


def expected_pcu(vt, share_pct):
    p5, p10 = PCU_TABLE[vt]
    if share_pct < 5:
        pcu = p5
    elif share_pct < 10:
        pcu = p5 + (p10 - p5) * (share_pct - 5) / 5
    else:
        pcu = p10
    return pcu


@pytest.mark.parametrize("vt", list(PCU_TABLE))
@pytest.mark.parametrize("share_pct, branch", [
    (2.0, "below5"), (4.99, "below5"), (5.0, "interp"), (6.0, "interp"), (7.5, "interp"),
    (9.0, "interp"), (10.0, "at10"), (30.0, "above10"),
])
def test_pcu_branches(vt, share_pct, branch):
    n = round(share_pct * 100)  # vehicles of vt out of 10000
    filler = "small_cars" if vt != "small_cars" else "big_cars"
    data = {vt: {"vehicles_per_day": n}, filler: {"vehicles_per_day": 10000 - n}}
    out = calculate_total_pcu(data)
    p5, p10 = PCU_TABLE[vt]
    if branch == "below5":
        assert out["pcu_values"][vt] == p5
    elif branch in ("at10", "above10"):
        assert out["pcu_values"][vt] == p10
    else:
        assert out["pcu_values"][vt] == pytest.approx(p5 + (p10 - p5) * (share_pct - 5) / 5)


def test_pcu_interpolation_literal_and_totals():
    # total 1000: small 800 (80%), hcv 60 (6%), two-wheelers 140 (14%)
    data = {"small_cars": {"vehicles_per_day": 800}, "hcv": {"vehicles_per_day": 60},
            "two_wheelers": {"vehicles_per_day": 140}}
    tables = {}
    out = calculate_total_pcu(data, tables)
    # hcv: 2.2 + (3.7 - 2.2) * (6 - 5) / 5 = 2.5
    assert out["pcu_values"] == {"small_cars": 1.0, "hcv": pytest.approx(2.5), "two_wheelers": 0.75}
    # daily PCU = 800*1 + 60*2.5 + 140*0.75 = 800 + 150 + 105 = 1055
    assert out["total_daily_pcu"] == pytest.approx(1055.0)
    assert out["total_pcu_per_hour"] == pytest.approx(1055 / 24)
    rows = {r["Vehicle"]: r for r in tables["pcu"]["rows"]}
    assert rows["hcv"]["Share_Pct"] == pytest.approx(6.0)
    assert rows["hcv"]["Daily_PCU"] == pytest.approx(150.0)
    assert rows["Total"]["ADT"] == 1000 and rows["Total"]["Daily_PCU"] == pytest.approx(1055.0)


def test_pcu_factor_not_rounded():
    # lcv 73 / 1000 = 7.3% -> 1.4 + 0.6 * 2.3 / 5 = 1.676 (not rounded to 1.68)
    data = {"lcv": {"vehicles_per_day": 73}, "small_cars": {"vehicles_per_day": 927}}
    assert calculate_total_pcu(data)["pcu_values"]["lcv"] == pytest.approx(1.676)


def test_pcu_zero_traffic_and_unknown_vehicle():
    assert calculate_total_pcu({"small_cars": {"vehicles_per_day": 0}}) == {
        "pcu_values": {}, "total_daily_pcu": 0.0, "total_pcu_per_hour": 0.0}
    with pytest.raises(ValueError):
        calculate_total_pcu({"rocket": {"vehicles_per_day": 5}})


# ===========================================================================
# 6. Congestion factors (IRC SP 30:2019 Tables 10 & 11)
# ===========================================================================
_T_L8 = {
    "small_cars": lambda x: -0.2441 * x**2 + 0.9003 * x + 0.99,
    "big_cars": lambda x: -0.2441 * x**2 + 0.9003 * x + 0.99,
    "two_wheelers": lambda x: 0.3973 * x + 1,
    "buses": lambda x: -0.0092 * x**2 + 0.4559 * x + 1,
    "lcv": lambda x: -0.1476 * x**2 + 0.5986 * x + 0.99,
    "hcv": lambda x: 0.2143 * x**2 + 0.457 * x + 1,
    "mcv": lambda x: -0.373 * x**2 + 0.7575 * x + 1,
}
TIME_CF = {  # Table 10
    "SL": {"small_cars": lambda x: 0.747 + 1.458 * x, "big_cars": lambda x: 0.747 + 1.458 * x,
           "two_wheelers": lambda x: 0.911 + 0.807 * x, "buses": lambda x: 0.838 + 1.307 * x,
           "lcv": lambda x: 0.880 + 1.200 * x, "hcv": lambda x: 0.858 + 1.101 * x,
           "mcv": lambda x: 0.858 + 1.101 * x},
    "IL": {"small_cars": lambda x: 0.930 + 1.025 * x, "big_cars": lambda x: 0.930 + 1.025 * x,
           "two_wheelers": lambda x: 0.776 + 0.728 * x, "buses": lambda x: 0.942 + 0.670 * x,
           "lcv": lambda x: 1.012 + 0.863 * x, "hcv": lambda x: 0.920 + 1.033 * x,
           "mcv": lambda x: 0.920 + 1.033 * x},
    "2L": {"small_cars": lambda x: 1.087 + 0.483 * x, "big_cars": lambda x: 1.087 + 0.483 * x,
           "two_wheelers": lambda x: 0.804 + 0.865 * x, "buses": lambda x: 0.864 + 0.543 * x,
           "lcv": lambda x: 0.925 + 0.573 * x, "hcv": lambda x: 0.878 + 0.561 * x,
           "mcv": lambda x: 0.878 + 0.561 * x},
    "4L": {"small_cars": lambda x: 0.4834 * x**2 + 0.4095 * x + 0.99,
           "big_cars": lambda x: 0.4834 * x**2 + 0.4095 * x + 0.99,
           "two_wheelers": lambda x: 1.1063 * x + 0.99,
           "buses": lambda x: 1.534 * x**2 - 0.2301 * x + 0.99,
           "lcv": lambda x: 0.8441 * x**2 + 0.4337 * x + 0.99,
           "hcv": lambda x: 1.1036 * x**2 + 0.4124 * x + 0.99,
           "mcv": lambda x: 0.3709 * x**2 + 0.4604 * x + 0.99},
    "6L": {"small_cars": lambda x: 2.1947 * x**2 - 0.3352 * x + 1,
           "big_cars": lambda x: 2.1947 * x**2 - 0.3352 * x + 1,
           "two_wheelers": lambda x: 0.8998 * x**2 + 0.9407 * x + 1,
           "buses": lambda x: 0.9412 * x**2 - 0.1881 * x + 1,
           "lcv": lambda x: 0.8441 * x**2 + 0.4337 * x + 0.99,
           "hcv": lambda x: 1.593 * x**2 - 0.0523 * x + 1,
           "mcv": lambda x: 1.0234 * x + 1},
    "8L": _T_L8,
    "EW": _T_L8,
}
_D_L8 = {
    "small_cars": lambda x: 0.5239 * x**2 - 0.9289 * x + 1.4847,
    "big_cars": lambda x: 0.7734 * x**2 - 1.3037 * x + 1.596,
    "two_wheelers": lambda x: 2.4879 * x**2 - 3.9095 * x + 2.6253,
    "buses": lambda x: 0.7734 * x**2 - 1.3037 * x + 1.596,
    "lcv": lambda x: 0.7707 * x**2 - 0.7214 * x + 1.0232,
    "hcv": lambda x: 0.9634 * x**2 - 0.9018 * x + 1.279,
    "mcv": lambda x: 1.2524 * x**2 - 1.1723 * x + 1.6627,
}
DIST_CF = {  # Table 11
    "SL": {"small_cars": lambda x: 0.924 + 0.680 * x, "big_cars": lambda x: 0.924 + 0.680 * x,
           "two_wheelers": lambda x: 0.990 + 0.830 * x, "buses": lambda x: 1.000 + 1.000 * x,
           "lcv": lambda x: 1.00 + 0.90 * x, "hcv": lambda x: 1.179 + 0.757 * x,
           "mcv": lambda x: 1.179 + 0.757 * x},
    "IL": {"small_cars": lambda x: 0.924 + 0.635 * x, "big_cars": lambda x: 0.924 + 0.635 * x,
           "two_wheelers": lambda x: 0.942 + 0.118 * x, "buses": lambda x: 0.800 + 1.200 * x,
           "lcv": lambda x: 0.90 + 1.00 * x, "hcv": lambda x: 1.104 + 0.755 * x,
           "mcv": lambda x: 1.104 + 0.755 * x},
    "2L": {"small_cars": lambda x: 0.893 + 0.259 * x, "big_cars": lambda x: 0.893 + 0.259 * x,
           "two_wheelers": lambda x: 0.917 + 0.112 * x, "buses": lambda x: 0.800 + 1.10 * x,
           "lcv": lambda x: 0.90 + 1.00 * x, "hcv": lambda x: 0.925 + 0.482 * x,
           "mcv": lambda x: 0.900 + 1.40 * x},
    "4L": {"small_cars": lambda x: 2.4405 * x**2 - 2.8919 * x + 1.8939,
           "big_cars": lambda x: 3.713 * x**2 - 4.2811 * x + 2.2173,
           "two_wheelers": lambda x: 4.9774 * x**2 - 4.8846 * x + 2.1831,
           "buses": lambda x: 3.713 * x**2 - 4.2811 * x + 2.2173,
           "lcv": lambda x: 2.2518 * x**2 - 1.2471 * x + 1.1348,
           "hcv": lambda x: 2.8147 * x**2 - 1.5589 * x + 1.4185,
           "mcv": lambda x: 3.6591 * x**2 - 2.0266 * x + 1.8441},
    "6L": {"small_cars": lambda x: 2.8163 * x**2 - 3.1278 * x + 1.9629,
           "big_cars": lambda x: 4.3108 * x**2 - 4.6276 * x + 2.3129,
           "two_wheelers": lambda x: 5.6528 * x**2 - 4.5691 * x + 1.9083,
           "buses": lambda x: 4.3108 * x**2 - 4.6276 * x + 2.3129,
           "lcv": lambda x: 14.990 * x**2 - 12.014 * x + 3.2242,
           "hcv": lambda x: 18.737 * x**2 - 15.017 * x + 4.0302,
           "mcv": lambda x: 24.3581 * x**2 - 19.522 * x + 5.2393},
    "8L": _D_L8,
    "EW": _D_L8,
}


def clamp(x):
    return 1 if x < 1 else 2 if x > 2 else x


@pytest.mark.parametrize("kind, fn, table", [
    ("time", cf.time_congestion_factors, TIME_CF),
    ("distance", cf.distance_congestion_factors, DIST_CF),
])
@pytest.mark.parametrize("lane", ["SL", "IL", "2L", "4L", "6L", "8L", "EW"])
@pytest.mark.parametrize("vc", [0.0, 0.25, 0.5, 0.8, 1.0])
def test_congestion_factors(kind, fn, table, lane, vc):
    raw = fn(lane, vc, cap=False)
    capped = fn(lane, vc)
    assert set(raw) == set(VEHICLES) == set(capped)
    for vt in VEHICLES:
        exp = table[lane][vt](vc)
        assert raw[vt] == pytest.approx(exp, **APPROX), (kind, lane, vt)
        assert capped[vt] == pytest.approx(clamp(exp), **APPROX), (kind, lane, vt)
        assert 1 <= capped[vt] <= 2


def test_congestion_factor_literals_and_clamping():
    # 2L time, small cars at vc=1: 1.087 + 0.483 = 1.57 (inside [1,2], unchanged)
    assert cf.time_congestion_factors("2L", 1.0)["small_cars"] == pytest.approx(1.57)
    # SL time, two-wheelers at vc=0: 0.911 -> clamped up to 1
    assert cf.time_congestion_factors("SL", 0.0, cap=False)["two_wheelers"] == pytest.approx(0.911)
    assert cf.time_congestion_factors("SL", 0.0)["two_wheelers"] == 1
    # 6L distance, mcv at vc=0: 5.2393 -> clamped down to 2
    assert cf.distance_congestion_factors("6L", 0.0, cap=False)["mcv"] == pytest.approx(5.2393)
    assert cf.distance_congestion_factors("6L", 0.0)["mcv"] == 2
    # SL distance, buses at vc=1.5 (not limited by the function): 2.5 -> 2
    assert cf.distance_congestion_factors("SL", 1.5, cap=False)["buses"] == pytest.approx(2.5)
    assert cf.distance_congestion_factors("SL", 1.5)["buses"] == 2
    # int vc accepted
    assert cf.distance_congestion_factors("2L", 1)["lcv"] == pytest.approx(1.9)


@pytest.mark.parametrize("fn", [cf.time_congestion_factors, cf.distance_congestion_factors])
@pytest.mark.parametrize("vc", ["0.5", None, True, [0.5]])
def test_congestion_factors_invalid_vc(fn, vc):
    with pytest.raises(ValueError):
        fn("2L", vc)


@pytest.mark.parametrize("fn", [cf.time_congestion_factors, cf.distance_congestion_factors])
@pytest.mark.parametrize("lane", ["2L_1W", "EW4", "XL", ""])
def test_congestion_factors_unknown_lane(fn, lane):
    with pytest.raises(ValueError):
        fn(lane, 0.5)


# ===========================================================================
# 7. calculate_total_adjusted_costs
# ===========================================================================
A_SYNTH = {  # WPI-adjusted per-vehicle base VOC (Rs/km/veh), round numbers
    "distanceCost": {"small_cars": {"IT": 4.0, "ET": 3.0}, "two_wheelers": {"IT": 1.0, "ET": 0.8},
                     "buses": {"IT": 12.0, "ET": 10.0}, "units": "Rs/km/veh"},
    "timeCost": {"small_cars": {"IT": 2.0, "ET": 1.5}, "two_wheelers": {"IT": 0.6, "ET": 0.5},
                 "buses": {"IT": 9.0, "ET": 7.0}, "units": "Rs/km/veh"},
}


def congestion_input(peak=(0.12, 0.08), capacity=200, free_flow=False, lane="2L", adt=None):
    adt = adt or {"small_cars": 600, "two_wheelers": 200, "ordinary_buses": 100, "deluxe_buses": 100}
    return traffic_input(adt, lane=lane, peak=peak, capacity=capacity, free_flow=free_flow)


def expected_adjusted_costs(a, adt, peak, capacity, lane_cls, free_flow):
    """Independent restatement of Step 3 / Step 4."""
    total = sum(adt.values())
    daily_pcu = sum(n * expected_pcu(vt, n / total * 100) for vt, n in adt.items())
    states = [(daily_pcu * s, s, True) for s in peak]
    off_hrs = 24 - len(peak)
    if off_hrs > 0:
        off_share = 1.0 - sum(peak)
        states.append((daily_pcu * off_share / off_hrs, off_share, False))
    out = {"d_it": 0.0, "d_et": 0.0, "t_it": 0.0, "t_et": 0.0, "states": []}
    for hourly_pcu, share, is_peak in states:
        vc = hourly_pcu / capacity
        used = min(vc, 1.0)
        out["states"].append((hourly_pcu, vc, used))
        for vt, n in adt.items():
            model = "buses" if vt in ("ordinary_buses", "deluxe_buses") else vt
            if n == 0 or model not in a["distanceCost"]:  # skipped, but still in the PCU
                continue
            if free_flow and not is_peak:
                cd = ct = 1.0
            else:
                cd = clamp(DIST_CF[lane_cls][model](used))
                ct = clamp(TIME_CF[lane_cls][model](used))
            eff = n * share
            out["d_it"] += a["distanceCost"][model]["IT"] * cd * eff
            out["d_et"] += a["distanceCost"][model]["ET"] * cd * eff
            out["t_it"] += a["timeCost"][model]["IT"] * ct * eff
            out["t_et"] += a["timeCost"][model]["ET"] * ct * eff
    return out


ADT_SYNTH = {"small_cars": 600, "two_wheelers": 200, "ordinary_buses": 100, "deluxe_buses": 100}


def test_adjusted_costs_literal_walkthrough():
    """Hand-computed Step 3/4 for small cars 600, two-wheelers 200, buses 100 + 100 on 2L."""
    tables = {}
    res = calculate_total_adjusted_costs(A_SYNTH, congestion_input(), tables=tables)
    # PCU: shares 60/20/10/10 % -> 1.0, 0.75, 3.7, 3.7; daily = 600 + 150 + 370 + 370 = 1490
    # Peak 1: 1490*0.12 = 178.8 -> vc 0.894 ; Peak 2: 1490*0.08 = 119.2 -> vc 0.596
    # Off-peak: 1490*0.8/22 = 54.1818... -> vc 0.270909...
    rows = tables["congestion_states_and_voc"]["rows"]
    by_state = {}
    for r in rows:
        by_state.setdefault(r["State"], r)
    assert by_state["Peak_Hour_1"]["Hourly_PCU"] == pytest.approx(178.8)
    assert by_state["Peak_Hour_1"]["VC_Calc"] == pytest.approx(0.894)
    assert by_state["Peak_Hour_2"]["VC_Used"] == pytest.approx(0.596)
    assert by_state["Off_Peak_Period"]["Hrs"] == 22
    assert by_state["Off_Peak_Period"]["Hourly_PCU"] == pytest.approx(1192 / 22, abs=1e-4)
    assert by_state["Off_Peak_Period"]["VC_Calc"] == pytest.approx(1192 / 22 / 200, abs=1e-4)

    vc1, vc2, vc3 = 0.894, 0.596, 1192 / 22 / 200
    # small cars, 2L: cd = 0.893 + 0.259 vc, ct = 1.087 + 0.483 vc (clamped to [1, 2])
    sc = [(clamp(0.893 + 0.259 * v), clamp(1.087 + 0.483 * v)) for v in (vc1, vc2, vc3)]
    # two-wheelers, 2L: cd = 0.917 + 0.112 vc, ct = 0.804 + 0.865 vc
    tw = [(clamp(0.917 + 0.112 * v), clamp(0.804 + 0.865 * v)) for v in (vc1, vc2, vc3)]
    # buses, 2L: cd = 0.800 + 1.10 vc, ct = 0.864 + 0.543 vc (both ordinary and deluxe)
    bs = [(clamp(0.800 + 1.10 * v), clamp(0.864 + 0.543 * v)) for v in (vc1, vc2, vc3)]
    shares = (0.12, 0.08, 0.8)
    d_et = sum(3.0 * sc[i][0] * 600 * s + 0.8 * tw[i][0] * 200 * s + 10.0 * bs[i][0] * 200 * s
               for i, s in enumerate(shares))
    t_et = sum(1.5 * sc[i][1] * 600 * s + 0.5 * tw[i][1] * 200 * s + 7.0 * bs[i][1] * 200 * s
               for i, s in enumerate(shares))
    d_it = sum(4.0 * sc[i][0] * 600 * s + 1.0 * tw[i][0] * 200 * s + 12.0 * bs[i][0] * 200 * s
               for i, s in enumerate(shares))
    t_it = sum(2.0 * sc[i][1] * 600 * s + 0.6 * tw[i][1] * 200 * s + 9.0 * bs[i][1] * 200 * s
               for i, s in enumerate(shares))
    assert res["distance_total"]["ET"] == pytest.approx(d_et, **APPROX)
    assert res["distance_total"]["IT"] == pytest.approx(d_it, **APPROX)
    assert res["time_total"]["ET"] == pytest.approx(t_et, **APPROX)
    assert res["time_total"]["IT"] == pytest.approx(t_it, **APPROX)
    assert res["total"]["ET"] == pytest.approx(d_et + t_et, **APPROX)
    assert res["total"]["IT"] == pytest.approx(d_it + t_it, **APPROX)
    assert res["unit"] == "Rs/km"

    # Eff_Veh = ADT x share; deluxe buses use the 'buses' base cost and formula
    dl = next(r for r in rows if r["State"] == "Peak_Hour_1" and r["Vehicle"] == "deluxe_buses")
    assert dl["Eff_Veh"] == pytest.approx(12.0)
    assert dl["cd"] == pytest.approx(round(bs[0][0], 4))
    assert dl["Adj_Dist_ET"] == pytest.approx(round(10.0 * bs[0][0] * 12.0, 4))


@pytest.mark.parametrize("lane", ["SL", "IL", "2L", "4L", "6L", "8L", "EW4", "2L_1W", "3L_1W"])
@pytest.mark.parametrize("peak, capacity, free_flow", [
    ((0.12, 0.08), 200, False),
    ((0.12, 0.08), 200, True),
    ((0.10, 0.10, 0.05), 50, False),    # every V/C > 1 -> used 1.0
    ((0.06,), 5000, False),             # light traffic -> low V/C
])
def test_adjusted_costs_against_restatement(lane, peak, capacity, free_flow):
    res = calculate_total_adjusted_costs(A_SYNTH, congestion_input(peak, capacity, free_flow, lane))
    e = expected_adjusted_costs(A_SYNTH, ADT_SYNTH, peak, capacity, LANE_CLASS[lane], free_flow)
    assert res["distance_total"]["IT"] == pytest.approx(e["d_it"], **APPROX)
    assert res["distance_total"]["ET"] == pytest.approx(e["d_et"], **APPROX)
    assert res["time_total"]["IT"] == pytest.approx(e["t_it"], **APPROX)
    assert res["time_total"]["ET"] == pytest.approx(e["t_et"], **APPROX)


def test_adjusted_costs_vc_capped_at_one():
    tables = {}
    calculate_total_adjusted_costs(A_SYNTH, congestion_input((0.5,), 100), tables=tables)
    r = next(x for x in tables["congestion_states_and_voc"]["rows"] if x["State"] == "Peak_Hour_1")
    assert r["VC_Calc"] == pytest.approx(1490 * 0.5 / 100)  # 7.45
    assert r["VC_Used"] == 1.0
    assert r["cd_Calc"] == pytest.approx(0.893 + 0.259)    # small cars at vc 1


def test_adjusted_costs_free_flow_off_peak_factors_are_one():
    tables = {}
    calculate_total_adjusted_costs(A_SYNTH, congestion_input(free_flow=True, capacity=10),
                                   tables=tables)
    rows = tables["congestion_states_and_voc"]["rows"]
    off = [r for r in rows if r["State"] == "Off_Peak_Period"]
    assert off and all(r["Free_Flow"] and r["cd"] == 1.0 and r["ct"] == 1.0 for r in off)
    peak = [r for r in rows if r["State"] != "Off_Peak_Period"]
    assert all(not r["Free_Flow"] for r in peak)
    assert any(r["cd"] != 1.0 for r in peak)


def test_adjusted_costs_no_congestion_equals_adt_weighted_base():
    a = {"distanceCost": {"small_cars": {"IT": 4.0, "ET": 3.0}},
         "timeCost": {"small_cars": {"IT": 2.0, "ET": 1.5}}}
    ti = traffic_input({"small_cars": 1000}, peak=(), free_flow=True)
    res = calculate_total_adjusted_costs(a, ti)
    # no peak hours, one 24 h off-peak state with share 1.0 and factors 1.0 -> 1000 x base
    assert res["distance_total"] == {"IT": pytest.approx(4000.0), "ET": pytest.approx(3000.0)}
    assert res["time_total"] == {"IT": pytest.approx(2000.0), "ET": pytest.approx(1500.0)}


def test_adjusted_costs_24_peak_hours_has_no_off_peak():
    tables = {}
    calculate_total_adjusted_costs(A_SYNTH, congestion_input(peak=[1 / 24] * 24), tables=tables)
    states = {r["State"] for r in tables["congestion_states_and_voc"]["rows"]}
    assert "Off_Peak_Period" not in states and len(states) == 24


def test_adjusted_costs_skips_zero_adt_and_missing_base():
    # mcv has ADT but no base cost in 'a' -> no cost rows, but its traffic still counts in the PCU;
    # ordinary buses ADT 0 -> skipped
    adt = {"small_cars": 600, "two_wheelers": 200, "deluxe_buses": 100, "mcv": 50}
    tables = {}
    res = calculate_total_adjusted_costs(A_SYNTH, congestion_input(adt=adt), tables=tables)
    vehicles = {r["Vehicle"] for r in tables["congestion_states_and_voc"]["rows"]}
    assert vehicles == {"small_cars", "two_wheelers", "deluxe_buses"}
    # total 950: mcv 5.263% -> 2.2 + 1.5 * (50/950*100 - 5) / 5 (not rounded); daily PCU includes it
    mcv_pcu = 2.2 + 1.5 * (50 / 950 * 100 - 5) / 5
    assert tables["pcu"]["rows"][-1]["Daily_PCU"] == pytest.approx(
        600 * 1.0 + 200 * 0.75 + 100 * 3.7 + 50 * mcv_pcu, abs=0.005)
    e = expected_adjusted_costs(A_SYNTH, adt, (0.12, 0.08), 200, "2L", False)
    assert res["distance_total"]["ET"] == pytest.approx(e["d_et"], **APPROX)
    assert res["time_total"]["IT"] == pytest.approx(e["t_it"], **APPROX)


def test_input_rejects_non_bool_free_flow():
    # Checked once, in the input block (before: again in the congestion calculator)
    import copy
    from fixed_inputs.Input import Input
    from three_ps_lcca_core.inputs.input import validate_input

    data = copy.deepcopy(Input)
    data["traffic_and_road_data"]["road_and_detour"]["force_free_flow_off_peak"] = "yes"
    checked = validate_input(data)
    assert not checked["success"]
    assert any("force_free_flow_off_peak: must be True or False" in error for error in checked["errors"])


# ===========================================================================
# 8. Golden end-to-end: traffic input -> voc_per_km
# ===========================================================================
GOLDEN_ADT = {"small_cars": 800, "two_wheelers": 140, "hcv": 60}
# Per-vehicle WPI-adjusted base (Dist_IT, Dist_ET, Time_IT, Time_ET) Rs/km/veh for this road
GOLDEN_BASE = {
    "small_cars": (9.573588280532725, 4.487900585145705, 7.857408352452794, 7.755952632507611),
    "two_wheelers": (3.1764740795716007, 1.4214176537660053, 2.3639604691706597, 2.3389990041200885),
    "hcv": (29.542863103882247, 15.222913185060007, 16.90442748409775, 15.732281649925458),
}
GOLDEN = {"d_it": 10411.70764858291, "d_et": 4967.655583558723,
          "t_it": 9961.99145489989, "t_et": 9767.803046759287}  # voc_per_km = d_et + t_et


def test_golden_voc_per_km():
    """Road 2L, W=7 m, RG=3000, RS=2, FL=1 (RF=3), HCV PWR=8, capacity 100 PCU/h,
    peak shares [0.10, 0.10], no free flow, synthetic WPI above.

    Step 1/2  per-vehicle WPI-adjusted base VOC (expected_model -> expected_summary)
    Step 2b   PCU: shares 80 / 14 / 6 % -> 1.0, 0.75, 2.2 + 1.5*(6-5)/5 = 2.5
              daily PCU = 800 + 105 + 150 = 1055
    Step 3    peak: 105.5 PCU/h -> V/C 1.055 -> used 1.0; off-peak: 1055*0.8/22 -> V/C 0.38364
              2L factors (clamped), Eff_Veh = ADT x share, Adj = cost x factor x Eff_Veh
    Step 4    voc_per_km = Total_ET
    """
    ti = traffic_input(GOLDEN_ADT, "2L", 7.0, 3000, 2.0, 1.0, pwr=8.0, peak=(0.10, 0.10),
                       capacity=100)
    tables = {}
    a = voc_core.main(ti, WPI, tables)
    res = calculate_total_adjusted_costs(a, ti, tables=tables)

    base = {vt: expected_summary(vt, expected_model(vt, "2L", 7.0, 3000, 2.0, 1.0, 8.0))
            for vt in GOLDEN_ADT}
    for vt in GOLDEN_ADT:  # Step 2 pinned
        assert a["distanceCost"][vt]["IT"] == pytest.approx(GOLDEN_BASE[vt][0], rel=1e-9)
        assert a["distanceCost"][vt]["ET"] == pytest.approx(GOLDEN_BASE[vt][1], rel=1e-9)
        assert a["timeCost"][vt]["IT"] == pytest.approx(GOLDEN_BASE[vt][2], rel=1e-9)
        assert a["timeCost"][vt]["ET"] == pytest.approx(GOLDEN_BASE[vt][3], rel=1e-9)
        assert base[vt] == pytest.approx(GOLDEN_BASE[vt], rel=1e-9)
    a_exp = {"distanceCost": {vt: {"IT": b[0], "ET": b[1]} for vt, b in base.items()},
             "timeCost": {vt: {"IT": b[2], "ET": b[3]} for vt, b in base.items()}}

    vc_peak, vc_off = 1.0, 1055 * 0.8 / 22 / 100
    exp = {"d_it": 0.0, "d_et": 0.0, "t_it": 0.0, "t_et": 0.0}
    for vc, share in ((vc_peak, 0.10), (vc_peak, 0.10), (vc_off, 0.8)):
        for vt, n in GOLDEN_ADT.items():
            cd = clamp(DIST_CF["2L"][vt](vc))
            ct = clamp(TIME_CF["2L"][vt](vc))
            exp["d_it"] += base[vt][0] * cd * n * share
            exp["d_et"] += base[vt][1] * cd * n * share
            exp["t_it"] += base[vt][2] * ct * n * share
            exp["t_et"] += base[vt][3] * ct * n * share

    # same result from the generic restatement
    gen = expected_adjusted_costs(a_exp, GOLDEN_ADT, (0.10, 0.10), 100, "2L", False)
    assert gen["d_et"] == pytest.approx(exp["d_et"], **APPROX)

    assert res["distance_total"]["IT"] == pytest.approx(exp["d_it"], **APPROX)
    assert res["distance_total"]["ET"] == pytest.approx(exp["d_et"], **APPROX)
    assert res["time_total"]["IT"] == pytest.approx(exp["t_it"], **APPROX)
    assert res["time_total"]["ET"] == pytest.approx(exp["t_et"], **APPROX)
    assert res["total"]["ET"] == pytest.approx(exp["d_et"] + exp["t_et"], **APPROX)

    # Pinned literal values (Rs/km for the whole day's traffic): any change to a
    # coefficient, table value, WPI rule or congestion step moves these.
    assert res["distance_total"]["IT"] == pytest.approx(GOLDEN["d_it"], rel=1e-9)
    assert res["distance_total"]["ET"] == pytest.approx(GOLDEN["d_et"], rel=1e-9)
    assert res["time_total"]["IT"] == pytest.approx(GOLDEN["t_it"], rel=1e-9)
    assert res["time_total"]["ET"] == pytest.approx(GOLDEN["t_et"], rel=1e-9)
    assert tables["final_voc_per_km"]["rows"][0]["voc_per_km"] == pytest.approx(
        GOLDEN["d_et"] + GOLDEN["t_et"], abs=1e-4)


# ===========================================================================
# 9. Report tables (light)
# ===========================================================================
REPORT_KEYS = {"inputs", "vehicle_speed", "component_breakdown", "vehicle_voc", "pcu",
               "congestion_states_and_voc", "final_voc_per_km"}


@pytest.fixture
def report_tables():
    ti = traffic_input(ALL_ADT, peak=(0.10, 0.10), capacity=1900)
    tables = {}
    a = voc_core.main(ti, WPI, tables)
    res = calculate_total_adjusted_costs(a, ti, tables=tables)
    return tables, res


def test_report_tables_shape_and_consistency(report_tables):
    tables, res = report_tables
    assert set(tables) == REPORT_KEYS
    for t in tables.values():
        assert set(t) == {"_notes", "rows"} and t["rows"]
    for r in tables["component_breakdown"]["rows"]:
        # Adj = Base x WPI (values rounded to 4 dp in the report)
        assert r["Adj_IT"] == pytest.approx(r["Base_IT"] * r["WPI"], rel=1e-3, abs=1e-3)
        assert r["Adj_ET"] == pytest.approx(r["Base_ET"] * r["WPI"], rel=1e-3, abs=1e-3)
    rows = tables["congestion_states_and_voc"]["rows"]
    final = tables["final_voc_per_km"]["rows"][0]
    for col in ("Adj_Dist_IT", "Adj_Dist_ET", "Adj_Time_IT", "Adj_Time_ET"):
        assert sum(r[col] for r in rows) == pytest.approx(final[col.replace("Adj_", "")], abs=1e-2)
    assert final["voc_per_km"] == final["Total_ET"]
    assert final["Total_ET"] == pytest.approx(res["total"]["ET"], abs=1e-4)


def test_report_data(report_tables):
    tables, _ = report_tables
    data = voc_report.report_data(tables)
    assert set(data["tables"]) == {"inputs", "vehicle_speed", "component_breakdown", "vehicle_voc_and_pcu",
                                   "congestion_states_and_voc", "final_voc_per_km"}
    step2 = {r["Vehicle"]: r for r in data["tables"]["vehicle_voc_and_pcu"]["rows"]}
    assert step2["deluxe_buses"]["Dist_ET"] == step2["ordinary_buses"]["Dist_ET"]  # shared bus model


def test_no_tables_no_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    ti = traffic_input(ALL_ADT)
    a = voc_core.main(ti, WPI)
    calculate_total_adjusted_costs(a, ti)
    assert list(tmp_path.iterdir()) == []


# ---------------------------------------------------------------------------
# Every report row, checked against its own formula (report values are rounded to 4 dp)
# ---------------------------------------------------------------------------
R4 = dict(rel=1e-6, abs=1e-4)
REPORT_ROAD = ("2L", 7.0, 3000, 2.0, 1.0)  # traffic_input defaults


def expected_base(vt, e):
    """Pre-WPI components in Rs/km/veh as {component: (IT, ET)}."""
    t_et, t_it, wheels = TYRE[vt]
    p, d = PETROL_SHARE[vt], 1 - PETROL_SHARE[vt]
    fp = FUEL_PRICE
    return {
        "tyre_cost": (t_it * wheels / e["TL"], t_et * wheels / e["TL"]),
        "fuel_cost": (p * e["petrol"] * fp["petrol"][1] / 1000 + d * e["diesel"] * fp["diesel"][1] / 1000,
                      p * e["petrol"] * fp["petrol"][0] / 1000 + d * e["diesel"] * fp["diesel"][0] / 1000),
        "engine_oil": (e["EOL"] * fp["engine_oil"][1] / 1000, e["EOL"] * fp["engine_oil"][0] / 1000),
        "other_oil": (e["OL"] * fp["other_oil"][1] / 10000, e["OL"] * fp["other_oil"][0] / 10000),
        "grease": (e["G"] * fp["grease"][1] / 10000, e["G"] * fp["grease"][0] / 10000),
        "spare_parts": (e["SP_IT"], e["SP_ET"]),
        "maintenance_labour": (e["ML"], e["ML"]),
        "fixed_cost": (e["FXC_IT"], e["FXC_ET"]),
        "depreciation_cost": (e["DC_IT"], e["DC_ET"]),
        "crew_cost": (e["crew"], e["crew"]),
        "passenger_time_cost": (e["PT"], e["PT"]),
        "commodity_holding_cost": (e["CHC"], e["CHC"]),
    }


def expected_raw(vt, e, comp):
    """Raw_Qty shown in the report for a component (None for spare parts and time costs)."""
    p = PETROL_SHARE[vt]
    return {
        "tyre_cost": e["TL"], "fuel_cost": p * e["petrol"] + (1 - p) * e["diesel"],
        "engine_oil": e["EOL"], "other_oil": e["OL"], "grease": e["G"],
        "maintenance_labour": e["ML"] * 100,  # paise/km
    }.get(comp)


def test_report_inputs_rows(report_tables):
    tables, _ = report_tables
    rows = {r["Key"]: r["Value"] for r in tables["inputs"]["rows"]}
    lane, W, RG, RS, FL = REPORT_ROAD
    assert rows["alternate_road_lane_type"] == lane and rows["carriage_width_in_m"] == W
    assert rows["road_roughness_mm_per_km"] == RG
    assert rows["rf_rise_and_fall_factor"] == RS + FL  # RF = RS + FL
    assert rows["hourly_capacity"] == 1900


def test_report_vehicle_speed_every_row(report_tables):
    tables, _ = report_tables
    lane, W, RG, RS, FL = REPORT_ROAD
    rows = {r["Vehicle"]: r["Speed_kmph"] for r in tables["vehicle_speed"]["rows"]}
    assert set(rows) == {"small_cars", "big_cars", "two_wheelers", "buses", "lcv", "hcv", "mcv"}
    for vt, speed in rows.items():
        e = expected_model(vt, LANE_CLASS[lane], W, RG, RS, FL, PWR)
        assert speed == pytest.approx(e["V"], **R4), vt


def test_report_component_breakdown_every_row(report_tables):
    tables, _ = report_tables
    lane, W, RG, RS, FL = REPORT_ROAD
    rows = tables["component_breakdown"]["rows"]
    models = {"small_cars", "big_cars", "two_wheelers", "buses", "lcv", "hcv", "mcv"}
    assert {r["Vehicle"] for r in rows} == models
    assert len(rows) == len(models) * 12  # 7 distance + 5 time components each
    for r in rows:
        vt, comp = r["Vehicle"], r["Component"]
        e = expected_model(vt, LANE_CLASS[lane], W, RG, RS, FL, PWR)
        dist, time = expected_adjusted(vt, e)
        adj_it, adj_et = {**dist, **time}[comp]
        base_it, base_et = expected_base(vt, e)[comp]
        raw = expected_raw(vt, e, comp)
        assert r["Type"] == ("Dist" if comp in dist else "Time"), (vt, comp)
        assert r["Raw_Qty"] == (None if raw is None else pytest.approx(raw, **R4)), (vt, comp)
        assert r["Base_IT"] == pytest.approx(base_it, **R4), (vt, comp)
        assert r["Base_ET"] == pytest.approx(base_et, **R4), (vt, comp)
        assert r["Adj_IT"] == pytest.approx(adj_it, **R4), (vt, comp)
        assert r["Adj_ET"] == pytest.approx(adj_et, **R4), (vt, comp)


def test_report_vehicle_voc_every_row(report_tables):
    tables, _ = report_tables
    lane, W, RG, RS, FL = REPORT_ROAD
    counts = {"small_cars": 5000, "big_cars": 2000, "two_wheelers": 3000, "buses": 500,
              "lcv": 600, "hcv": 400, "mcv": 100}
    rows = {r["Vehicle"]: r for r in tables["vehicle_voc"]["rows"]}
    assert set(rows) == set(counts)
    for vt, n in counts.items():
        e = expected_model(vt, LANE_CLASS[lane], W, RG, RS, FL, PWR)
        d_it, d_et, t_it, t_et = expected_summary(vt, e)
        r = rows[vt]
        assert r["ADT"] == n
        assert r["Speed_kmph"] == pytest.approx(e["V"], **R4)
        assert (r["Dist_IT"], r["Dist_ET"], r["Time_IT"], r["Time_ET"]) == pytest.approx(
            (d_it, d_et, t_it, t_et), **R4), vt


def test_report_pcu_every_row(report_tables):
    tables, _ = report_tables
    total = sum(ALL_ADT.values())
    rows = {r["Vehicle"]: r for r in tables["pcu"]["rows"]}
    daily = 0.0
    for vt, n in ALL_ADT.items():
        share = n / total * 100
        pcu = expected_pcu(vt, share)
        daily += n * pcu
        r = rows[vt]
        assert r["ADT"] == n
        assert r["Share_Pct"] == pytest.approx(share, **R4), vt
        assert r["PCU"] == pytest.approx(pcu), vt
        assert r["Daily_PCU"] == pytest.approx(n * pcu, **R4), vt
    assert rows["Total"]["ADT"] == total
    assert rows["Total"]["Daily_PCU"] == pytest.approx(daily, **R4)


def test_report_congestion_every_row(report_tables):
    tables, _ = report_tables
    lane, W, RG, RS, FL = REPORT_ROAD
    cls, peak, capacity = LANE_CLASS[lane], (0.10, 0.10), 1900
    total = sum(ALL_ADT.values())
    daily_pcu = sum(n * expected_pcu(vt, n / total * 100) for vt, n in ALL_ADT.items())
    states = {f"Peak_Hour_{i + 1}": (1, s, daily_pcu * s) for i, s in enumerate(peak)}
    off_share = 1 - sum(peak)
    states["Off_Peak_Period"] = (22, off_share, daily_pcu * off_share / 22)
    rows = tables["congestion_states_and_voc"]["rows"]
    assert len(rows) == len(states) * len(ALL_ADT)  # one row per (state, vehicle with ADT > 0)
    for r in rows:
        hrs, share, hourly = states[r["State"]]
        vc = hourly / capacity
        model = "buses" if r["Vehicle"] in ("ordinary_buses", "deluxe_buses") else r["Vehicle"]
        cd_raw, ct_raw = DIST_CF[cls][model](min(vc, 1.0)), TIME_CF[cls][model](min(vc, 1.0))
        cd, ct = clamp(cd_raw), clamp(ct_raw)
        eff = ALL_ADT[r["Vehicle"]] * share
        d_it, d_et, t_it, t_et = expected_summary(model, expected_model(model, cls, W, RG, RS, FL, PWR))
        where = (r["State"], r["Vehicle"])
        assert r["Hrs"] == hrs and r["Share"] == pytest.approx(share, **R4), where
        assert r["Hourly_PCU"] == pytest.approx(hourly, **R4), where
        assert r["VC_Calc"] == pytest.approx(vc, **R4), where
        assert r["VC_Used"] == pytest.approx(min(vc, 1.0), **R4), where
        assert r["Free_Flow"] is False
        assert r["Eff_Veh"] == pytest.approx(eff, **R4), where
        assert r["cd_Calc"] == pytest.approx(cd_raw, **R4) and r["cd"] == pytest.approx(cd, **R4), where
        assert r["ct_Calc"] == pytest.approx(ct_raw, **R4) and r["ct"] == pytest.approx(ct, **R4), where
        assert r["Adj_Dist_IT"] == pytest.approx(d_it * cd * eff, **R4), where
        assert r["Adj_Dist_ET"] == pytest.approx(d_et * cd * eff, **R4), where
        assert r["Adj_Time_IT"] == pytest.approx(t_it * ct * eff, **R4), where
        assert r["Adj_Time_ET"] == pytest.approx(t_et * ct * eff, **R4), where


def test_report_final_row_totals(report_tables):
    tables, res = report_tables
    f = tables["final_voc_per_km"]["rows"][0]
    assert f["Dist_IT"] == pytest.approx(res["distance_total"]["IT"], abs=1e-4)
    assert f["Dist_ET"] == pytest.approx(res["distance_total"]["ET"], abs=1e-4)
    assert f["Time_IT"] == pytest.approx(res["time_total"]["IT"], abs=1e-4)
    assert f["Time_ET"] == pytest.approx(res["time_total"]["ET"], abs=1e-4)
    assert f["Total_IT"] == pytest.approx(f["Dist_IT"] + f["Time_IT"], abs=2e-4)
    assert f["Total_ET"] == pytest.approx(f["Dist_ET"] + f["Time_ET"], abs=2e-4)


# ===========================================================================
# 10. VOC into the daily road user cost (voc_per_km x reroute distance)
# ===========================================================================
from three_ps_lcca_core.core.road_user_cost.calculate_total_ruc_per_day import calculate_total_ruc_per_day
from three_ps_lcca_core.core.road_user_cost.main import calculate_road_user_costs


def ruc_parts(voc_et, vot, acc):
    return {"vehicle_operation_cost": {"total": {"ET": voc_et, "IT": 999.0}},
            "value_of_time": {"total_Cost": vot},
            "accident_cost": {"total_accident_cost_INR_per_day": acc}}


def test_daily_ruc_uses_voc_et_times_distance():
    # 1000 Rs/km x 2.5 km + 300 + 200 = 3000 (IT is ignored)
    assert calculate_total_ruc_per_day(ruc_parts(1000.0, 300.0, 200.0), 2.5)["total_daily_ruc"] == 3000.0
    # not rounded: 1234.56789 x 0.175 = 216.04938075
    assert calculate_total_ruc_per_day(ruc_parts(1234.56789, 0.0, 0.0), 0.175)["total_daily_ruc"] == pytest.approx(
        216.04938075)
    # zero distance -> VOC contributes nothing
    assert calculate_total_ruc_per_day(ruc_parts(1e6, 10.0, 5.0), 0.0)["total_daily_ruc"] == 15.0


def test_daily_ruc_missing_key_raises():
    parts = ruc_parts(1.0, 1.0, 1.0)
    del parts["value_of_time"]
    with pytest.raises(ValueError):
        calculate_total_ruc_per_day(parts, 1.0)


def test_road_user_costs_voc_part_end_to_end(tmp_path, monkeypatch):
    from fixed_inputs.Input import Input
    from fixed_inputs.wpi import wpi
    monkeypatch.chdir(tmp_path)  # the road user cost never writes files
    ti = Input["traffic_and_road_data"]
    res = calculate_road_user_costs(copy.deepcopy(ti), wpi)
    a = voc_core.main(copy.deepcopy(ti), wpi)
    voc = calculate_total_adjusted_costs(a, copy.deepcopy(ti))
    assert res["vehicle_operation_cost"]["total"]["ET"] == pytest.approx(voc["total"]["ET"], **APPROX)
    dist = ti["road_and_detour"]["additional_reroute_distance_km"]
    expected = (voc["total"]["ET"] * dist + res["value_of_time"]["total_Cost"]
                + res["accident_cost"]["total_accident_cost_INR_per_day"])
    assert res["total_daily_ruc"] == pytest.approx(expected, rel=1e-12)
    assert list(tmp_path.iterdir()) == []


def test_road_user_costs_zero_adt_gives_zero_voc():
    ti = traffic_input({})
    res = calculate_road_user_costs(ti, WPI)
    assert res["vehicle_operation_cost"]["total"] == {"IT": 0.0, "ET": 0.0}
    assert res["total_daily_ruc"] == 0.0


# ---------------------------------------------------------------------------
# Speed and tyre life must be positive (a zero or NaN value is rejected)
# ---------------------------------------------------------------------------
from three_ps_lcca_core.core.road_user_cost.vehicle_operation_cost.utils.vocOutputBuilder import build_voc_output

_BUILDER_PARAMS = ("petrol", "diesel", "SP_ET", "SP_IT", "ML", "TL", "EOL", "OL", "G",
                   "FXC_ET", "FXC_IT", "DC_ET", "DC_IT", "PT", "crew", "CHC", "UPD")


def _builder_args(**overrides):
    args = {name: 1.0 for name in _BUILDER_PARAMS}
    args.update(vt="small_cars", i_lane="4L", lane="4L", velocity=50.0)
    args.update(overrides)
    return args


def test_builder_accepts_positive_speed_and_tyre_life():
    out = build_voc_output(**_builder_args())
    assert out["velocity"]["value"] == 50.0


@pytest.mark.parametrize("velocity", [0.0, -5.0, float("nan")])
def test_builder_rejects_bad_speed(velocity):
    with pytest.raises(ValueError, match="speed for small_cars must be positive"):
        build_voc_output(**_builder_args(velocity=velocity))


@pytest.mark.parametrize("tyre_life, state", [(0.0, r"is 0,"), (-100.0, r"is negative \(-100\.0000\),")])
def test_builder_sets_tyre_life_0_or_below_to_0_with_a_warning(tyre_life, state):
    with pytest.warns(UserWarning, match=f"Tyre life for small_cars {state} so tyre cost per km cannot be calculated"):
        out = build_voc_output(**_builder_args(TL=tyre_life))
    assert out["VOC_summary"]["distance_related"]["tyre_life"]["value"] == 0.0


def test_builder_rejects_nan_tyre_life():
    with pytest.raises(ValueError, match="tyre life for small_cars is NaN"):
        build_voc_output(**_builder_args(TL=float("nan")))


def test_negative_tyre_life_gives_0_tyre_cost_and_a_warning():
    # Cars on a very rough road: RG / W pushes tyre life below 0 while speed stays positive
    with pytest.warns(UserWarning, match="Tyre life for small_cars"):
        out = smallCars.compute_voc(model_input("small_cars", "4L", 5.5, 15000, 0.0, 0.0))
    assert out["velocity"]["value"] > 0
    assert out["VOC_summary"]["distance_related"]["tyre_life"]["value"] == 0.0
    tyre = VOCPostProcessor(WPI).process({"small_cars": out})["distanceCost"]["small_cars"]["tyre_cost"]
    assert (tyre["IT"], tyre["ET"]) == (0.0, 0.0)


@pytest.mark.parametrize("module, vt", [(hcv, "hcv"), (mcv, "mcv")])
def test_heavy_diesel_below_zero_is_set_to_zero_with_a_warning(module, vt):
    # A very high pwr makes the IRC diesel equation negative: the value is 0 and a warning is given
    with pytest.warns(UserWarning, match="diesel equation"):
        out = module.compute_voc(model_input(vt, "2L", 7.0, 2000, 0.0, 0.0, pwr=60))
    assert out["VOC_summary"]["distance_related"]["fuel_consumption"]["diesel"] == 0


@pytest.mark.parametrize("module, vt", [(hcv, "hcv"), (mcv, "mcv")])
def test_heavy_diesel_with_usual_pwr_has_no_warning(module, vt):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out = module.compute_voc(model_input(vt, "2L", 7.0, 2000, 0.0, 0.0, pwr=8))
    assert out["VOC_summary"]["distance_related"]["fuel_consumption"]["diesel"] > 0


def test_bus_diesel_below_zero_is_set_to_zero_with_a_warning():
    # A steep fall makes the IRC diesel equation negative
    with pytest.warns(UserWarning, match="diesel equation of 'buses'"):
        out = buses.compute_voc(model_input("buses", "4L", 3.75, 1000, 0.0, 100.0))
    assert out["VOC_summary"]["distance_related"]["fuel_consumption"]["diesel"] == 0


def test_bus_other_oil_below_zero_is_set_to_zero_with_a_warning():
    # A wide, smooth road makes the IRC other oil equation negative
    with pytest.warns(UserWarning, match="other oil equation of 'buses'"):
        out = buses.compute_voc(model_input("buses", "SL", 14.0, 1000, 0.0, 0.0))
    assert out["VOC_summary"]["distance_related"]["other_oil"]["value"] == 0


@pytest.mark.parametrize("vt", VEHICLES)
def test_speed_0_gives_a_value_error_not_zero_division(vt, monkeypatch):
    # Speed is checked before it is used in any division
    monkeypatch.setattr(MODELS[vt], "extract_vehicle_inputs",
                        lambda vi: (vt, 7.0, 2000, 0.0, 0.0, "2L", "not_a_lane", 0.0))
    with pytest.raises(ValueError, match=f"speed for {vt} must be positive, got 0.00 km/h"):
        MODELS[vt].compute_voc({"vehicle_type": vt, "power_weight_ratio_pwr": 8.0})
