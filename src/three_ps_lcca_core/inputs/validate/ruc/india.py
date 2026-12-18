"""India road user cost (IRC): the traffic_and_road_data block and the WPI
(wholesale price index). Used when use_global_road_user_calculations = False."""
import warnings

from three_ps_lcca_core.inputs.input_validation import number, number_list, shown, text, validate_at, yes_no

# Allowed rounding error when percentages must add up to 100
PERCENT_SUM_TOLERANCE = 0.1

VEHICLE_TYPES = ["small_cars", "big_cars", "two_wheelers", "ordinary_buses", "deluxe_buses", "lcv", "hcv", "mcv"]

VEHICLE = {
    "vehicles_per_day": number(min=0),
    "kgCO2e_per_km": number(min=0),
    "accident_share_percent": number(min=0),
    # Needed only for hcv and mcv
    "power_weight_ratio": number(above=0, optional=True),
}

VEHICLE_DATA = {vehicle_type: VEHICLE for vehicle_type in VEHICLE_TYPES}


def total_vehicles_per_day(vehicle_data):
    """ADT: vehicles_per_day of all vehicle types together."""
    return sum(vehicle["vehicles_per_day"] for vehicle in vehicle_data.values())


def check_vehicle_data(vehicle_data):
    problems = []
    for heavy in ("hcv", "mcv"):
        vehicle = vehicle_data[heavy]
        if vehicle["vehicles_per_day"] > 0 and vehicle["power_weight_ratio"] is None:
            problems.append((f"{heavy}.power_weight_ratio", "needed when vehicles_per_day > 0"))

    accident_total = sum(vehicle["accident_share_percent"] for vehicle in vehicle_data.values())
    if total_vehicles_per_day(vehicle_data) > 0 and abs(accident_total - 100) > PERCENT_SUM_TOLERANCE:
        problems.append((None, f"accident_share_percent of all vehicles must add up to 100 "
                               f"(±{PERCENT_SUM_TOLERANCE}), got {accident_total}"))
    return problems


ACCIDENT_SEVERITY_DISTRIBUTION = {
    "minor_percent": number(min=0),
    "major_percent": number(min=0),
    "fatal_percent": number(min=0),
}


def check_accident_severity(severity):
    # All 0 is not accepted: it would make the accident cost 0 without a message
    total = severity["minor_percent"] + severity["major_percent"] + severity["fatal_percent"]
    if abs(total - 100) > PERCENT_SUM_TOLERANCE:
        return [(None, f"must add up to 100 (±{PERCENT_SUM_TOLERANCE}), got {total}")]
    return []


ROAD_AND_DETOUR = {
    "alternate_road_lane_type": text(),
    "carriage_width_in_m": number(above=0),
    "road_roughness_mm_per_km": number(above=0),
    "road_rise_m_per_km": number(min=0),
    "road_fall_m_per_km": number(min=0),
    "additional_reroute_distance_km": number(min=0),
    "additional_travel_time_min": number(min=0),
    "crash_rate_accidents_per_million_road_km_per_day": number(min=0),
    # Crash rate multiplier in the work zone (FHWA gives 1.2 to 1.9); the validator warns on odd values
    "work_zone_multiplier": number(min=0),
    # Share of the daily traffic in each peak hour, for example [0.1, 0.1]. [] means no peak hours.
    "peak_hour_traffic_fraction_per_hour": number_list("for example [0.1, 0.1], or [] for no peak hours"),
    "hourly_capacity": number(above=0),
    "force_free_flow_off_peak": yes_no(),
}


def check_lane_type(road):
    # Imported here, not at the top: core imports inputs, so a top import would be a loop
    from three_ps_lcca_core.core.road_user_cost.carriage_width_info.carriagewayStandards import (
        CarriagewayStandards)
    name = "alternate_road_lane_type"
    lane_types, _ = CarriagewayStandards.list_types()
    if road[name] not in lane_types:
        return [(name, f"'{road[name]}' is not valid. Expected one of {lane_types}")]
    return []


# Above the FHWA work zone values (1.2 to 1.9) with a margin; not from an official document
WORK_ZONE_MULTIPLIER_HIGH = 3


def road_warnings(road):
    """Values that do not stop the run but may be a mistake. road is the clean block."""
    from three_ps_lcca_core.core.road_user_cost.carriage_width_info.carriagewayStandards import (
        CarriagewayStandards)
    messages = []
    standard_capacity = CarriagewayStandards.get_capacity(road["alternate_road_lane_type"])
    if road["hourly_capacity"] != standard_capacity:
        messages.append(f"hourly_capacity ({road['hourly_capacity']}) differs from the standard "
                        f"for lane type {road['alternate_road_lane_type']} ({standard_capacity}).")
    # A work zone usually increases the crash rate (FHWA-HOP-12-005 gives 1.2 to 1.9).
    # No official document gives an upper limit, so the message does not state one.
    if road["work_zone_multiplier"] < 1:
        messages.append("work_zone_multiplier is less than 1, so the work zone decreases the accident cost.")
    if road["work_zone_multiplier"] > WORK_ZONE_MULTIPLIER_HIGH:
        messages.append("work_zone_multiplier is unusually high. Make sure that the value is correct.")
    return messages


def check_peak_hours(road):
    name = "peak_hour_traffic_fraction_per_hour"
    peak = road[name]
    problems = []
    if any(not 0 < share <= 1 for share in peak):
        problems.append((name, "each value must be above 0 and at most 1"))
    if sum(peak) > 1 + 1e-9:
        problems.append((name, f"must add up to at most 1, got {sum(peak)}"))
    if len(peak) > 24:
        problems.append((name, f"can have at most 24 values (hours in a day), got {len(peak)}"))
    # 24 peak hours leave no off-peak hours to carry the rest of the traffic
    if len(peak) == 24 and abs(sum(peak) - 1) > 1e-6:
        problems.append((name, f"24 values must add up to 1, got {sum(peak)}"))
    return problems


TRAFFIC_AND_ROAD_DATA = {
    "vehicle_data": VEHICLE_DATA,
    "accident_severity_distribution": ACCIDENT_SEVERITY_DISTRIBUTION,
    "road_and_detour": ROAD_AND_DETOUR,
}


def validate_india_ruc_input(traffic, errors):
    """The traffic_and_road_data block of the India road user cost.
    None when there is no traffic (ADT = 0): then the road and accident blocks are not
    needed, so they are not checked."""
    if traffic is None:
        errors.append("traffic_and_road_data: missing (needed when use_global_road_user_calculations = False)")
        return None
    prefix = "traffic_and_road_data"
    vehicle_data = validate_at(traffic, "vehicle_data", VEHICLE_DATA, errors, check_vehicle_data,
                               path_prefix=prefix)
    if not vehicle_data or total_vehicles_per_day(vehicle_data) == 0:
        return None
    road = validate_at(traffic, "road_and_detour", ROAD_AND_DETOUR, errors,
                       check_lane_type, check_peak_hours, path_prefix=prefix)
    if road is not None:
        for message in road_warnings(road):
            warnings.warn(f"{prefix}.road_and_detour.{message}", UserWarning, stacklevel=2)
    return {
        "vehicle_data": vehicle_data,
        "accident_severity_distribution": validate_at(
            traffic, "accident_severity_distribution", ACCIDENT_SEVERITY_DISTRIBUTION, errors,
            check_accident_severity, path_prefix=prefix),
        "road_and_detour": road,
    }


# ---------------------------------------------------------------- WPI

# WPI = wholesale price index: one factor per cost item for each vehicle type.
WPI_ITEMS = [
    "petrol", "diesel", "engine_oil", "other_oil", "grease", "property_damage", "tyre_cost", "spare_parts",
    "fixed_depreciation", "commodity_holding_cost", "passenger_cost", "crew_cost", "fatal", "major", "minor",
    "vot_cost",
]

VEHICLE_WPI = {item: number(above=0) for item in WPI_ITEMS}

WPI_BLOCK = {vehicle_type: VEHICLE_WPI for vehicle_type in VEHICLE_TYPES}


def year_warning(year):
    """Give the warning text for a WPI year that is not a positive whole number, else None."""
    year_is_valid = isinstance(year, int) and not isinstance(year, bool) and year > 0
    if year_is_valid:
        return None
    return f"wpi.year: the year is metadata and is not used in the calculation. Expected a positive whole number, got {shown(year)}."


def validate_wpi(data):
    """Check the WPI.

    Returns a dict, the same as validate_input:
        success: True when the WPI has no problems.
        errors:  every problem found, one line each (empty on success).
        inputs:  the clean copy {"WPI": ..., "year": ...}, or None when success is False.
    """
    if data is None:
        return {"success": False, "errors": ["wpi: missing (needed when there is traffic)"], "inputs": None}
    if not isinstance(data, dict):
        return {"success": False, "errors": [f"wpi: must be a dict of values, got {shown(data)}"], "inputs": None}
    errors = []
    wpi = validate_at(data, "WPI", WPI_BLOCK, errors)
    if errors:
        return {"success": False, "errors": errors, "inputs": None}

    # year is metadata only: the calculation does not read it, so a bad or missing year
    # gives a warning, not an error. It is None when left out.
    year = data.get("year")
    message = year_warning(year)
    if message is not None:
        warnings.warn(message, UserWarning, stacklevel=2)
    return {"success": True, "errors": [], "inputs": {"WPI": wpi, "year": year}}
