from ..road_user_cost.carriage_width_info.carriagewayStandards import (
    CarriagewayStandards,
)
from ..road_user_cost.vehicle_operation_cost.core import model_inputs, normalize_input
from ..road_user_cost.vehicle_operation_cost.utils.vocOutputBuilder import SpeedError
from ..stage_cost_v2.schedule import activity_intervals, demolition_months
import warnings

MAX_OCCURRENCES = 10_000
# Above the FHWA work zone values (1.2 to 1.9) with a margin; not from an official document
WORK_ZONE_MULTIPLIER_HIGH = 3
STAGE_COSTS = "maintenance_and_stage_parameters.stage_costs"
# Activity name (as in the schedule) -> input path, so each message names the key to change
INTERVAL_PATHS = {
    "routine_inspection": f"{STAGE_COSTS}.routine.inspection.interval_in_years",
    "periodic_maintenance": f"{STAGE_COSTS}.routine.maintenance.interval_in_years",
    "major_inspection": f"{STAGE_COSTS}.major.inspection.interval_in_years",
    "major_repair": f"{STAGE_COSTS}.major.repair.interval_in_years",
    "bearing_replacement": f"{STAGE_COSTS}.replacement_of_bearings.interval_in_years",
    "expansion_joint_replacement": f"{STAGE_COSTS}.replacement_of_expansion_joints.interval_in_years",
}


def ironclad_validator(input, suggestions, wpi=None):
    """
    Checks across blocks, after each block was checked by InputMetaData /
    InputGlobalMetaData / WPIMetaData. input is the checked input as a dict (to_dict()).

    Args:
        input (dict): Checked project input.
        suggestions (dict): IRC standard suggestions (lane codes).
        wpi (dict, optional): Checked wholesale price index. Required in detailed mode
            when there is traffic.
    """

    report = {"errors": [], "warnings": [], "info": []}

    gp = input["general_parameters"]
    stage_params = input["maintenance_and_stage_parameters"]
    service_life = gp["service_life_years"]
    analysis_period = gp["analysis_period_years"]
    intervals = {INTERVAL_PATHS[name]: years for name, years in activity_intervals(stage_params).items()}

    # Each item is computed once per occurrence: cap the count so a tiny interval or a huge
    # analysis period is rejected instead of running for hours
    for name, step in {"general_parameters.service_life_years": service_life, **intervals}.items():
        if analysis_period / step > MAX_OCCURRENCES:
            report["errors"].append(
                f"{name}: analysis period ({analysis_period} years) / {step} years gives more than "
                f"{MAX_OCCURRENCES} occurrences. Use a longer interval or a shorter analysis period."
            )

    # The bridge has to be built and demolished within the analysis period
    construction_months = gp["construction_period_months"]
    demolition_duration = demolition_months(stage_params)
    if construction_months + demolition_duration > analysis_period * 12:
        report["errors"].append(
            f"construction period ({construction_months} months) + demolition duration ({demolition_duration} months) "
            f"is longer than the analysis period ({analysis_period} years)."
        )

    # A repair cannot start while the previous one is still running: the overlapping one is dropped
    repair = stage_params["stage_costs"]["major"]["repair"]
    if repair["duration_in_months"] > repair["interval_in_years"] * 12:
        report["warnings"].append(
            f"{STAGE_COSTS}.major.repair: duration ({repair['duration_in_months']} months) is longer than "
            f"the interval ({repair['interval_in_years']} years), so repairs that start while the previous one is running "
            f"are dropped."
        )

    # An interval >= service life never happens -> cost is 0
    for name, interval in intervals.items():
        if interval >= service_life:
            report["warnings"].append(
                f"{name} ({interval} years) is not shorter than "
                f"service life ({service_life} years), so it never happens and its cost is 0."
            )

    # Global mode, or detailed mode with no traffic (ADT = 0): the traffic checks do not apply
    traffic = input.get("traffic_and_road_data")
    if traffic is None:
        return report
    road = traffic["road_and_detour"]

    lane_code = road["alternate_road_lane_type"]
    valid_lane_codes = [lane["code"] for lane in suggestions["road_geometry"]["lane_types"]]
    if lane_code not in valid_lane_codes:
        report["errors"].append(
            f"traffic_and_road_data.road_and_detour.alternate_road_lane_type: '{lane_code}' "
            f"is not valid. Expected one of {valid_lane_codes}."
        )
    else:
        standard_capacity = CarriagewayStandards.get_capacity(lane_code)
        if road["hourly_capacity"] != standard_capacity:
            report["info"].append(
                f"User-provided hourly_capacity ({road['hourly_capacity']}) "
                f"differs from standard ({standard_capacity})."
            )

        # The IRC speed equations fall to 0 on very rough or hilly roads; no cost can be found then.
        # Run each vehicle model once here so the run stops before the calculation starts.
        for vt, model, model_input in model_inputs(normalize_input(traffic)):
            with warnings.catch_warnings():
                # The calculation gives these warnings again
                warnings.simplefilter("ignore")
                try:
                    model.compute_voc(model_input)
                except SpeedError as e:
                    report["errors"].append(
                        f"traffic_and_road_data.road_and_detour: {e}. Check road_roughness_mm_per_km, "
                        "road_rise_m_per_km and road_fall_m_per_km."
                    )

    # A work zone usually increases the crash rate (FHWA-HOP-12-005 gives 1.2 to 1.9).
    # No official document gives an upper limit, so the message does not state one.
    work_zone_multiplier = road["work_zone_multiplier"]
    if work_zone_multiplier < 1:
        report["warnings"].append(
            "work_zone_multiplier is less than 1, so the work zone decreases the accident cost."
        )
    if work_zone_multiplier > WORK_ZONE_MULTIPLIER_HIGH:
        report["warnings"].append(
            "work_zone_multiplier is unusually high. Make sure that the value is correct."
        )

    if wpi is None:
        report["errors"].append(
            "wpi is required in detailed mode when traffic is not 0 (vehicles_per_day > 0)."
        )

    return report
