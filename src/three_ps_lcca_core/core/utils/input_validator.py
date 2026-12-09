from ..road_user_cost.carriage_width_info.carriagewayStandards import (
    CarriagewayStandards,
)

MAX_OCCURRENCES = 10_000
# Above the FHWA work zone values (1.2 to 1.9) with a margin; not from an official document
WORK_ZONE_MULTIPLIER_HIGH = 3


def ironclad_validator(input, suggestions, wpi=None, eval_wpi=True):
    """
    Ironclad validator for OSDAG LCC inputs.
    Assumes:
    - All domain validation is enforced inside dataclasses.
    - This layer validates ecosystem consistency only.

    Args:
        input (dict): Project input dictionary.
        suggestions (dict): IRC standard suggestions for sync validation.
        wpi (dict, optional): Wholesale price index data. Required when eval_wpi is True.
        eval_wpi (bool): If True, validates WPI mapping integrity. Default is True.
                         Set to False when use_global_road_user_calculations is True.
    """

    report = {"errors": [], "warnings": [], "info": []}

    gp = input["general_parameters"]
    is_global = gp["use_global_road_user_calculations"]

    # --------------------------------------------------
    # USE-STAGE INTERVALS (an interval >= service life never happens -> cost is 0)
    # --------------------------------------------------

    use = input.get("maintenance_and_stage_parameters", {}).get("stage_costs", {})
    service_life = gp.get("service_life_years")
    intervals = {
        "routine -> inspection": use.get("routine", {}).get("inspection", {}).get("interval_in_years"),
        "routine -> maintenance": use.get("routine", {}).get("maintenance", {}).get("interval_in_years"),
        "major -> inspection": use.get("major", {}).get("inspection", {}).get("interval_in_years"),
        "major -> repair": use.get("major", {}).get("repair", {}).get("interval_in_years"),
        "replacement_of_bearings": use.get("replacement_of_bearings", {}).get("interval_in_years"),
        "replacement_of_expansion_joints": use.get("replacement_of_expansion_joints", {}).get(
            "interval_in_years"
        ),
    }
    # Each item is computed once per occurrence: cap the count so a tiny interval or a huge
    # analysis period is rejected instead of running for hours
    analysis_period = gp.get("analysis_period_years")
    if analysis_period is not None:
        for name, step in {"service life (reconstructions)": service_life, **intervals}.items():
            if step and analysis_period / step > MAX_OCCURRENCES:
                report["errors"].append(
                    f"{name}: analysis period ({analysis_period} years) / {step} years gives more than "
                    f"{MAX_OCCURRENCES} occurrences. Use a longer interval or a shorter analysis period."
                )

    # The bridge has to be built and demolished within the analysis period
    construction_months = gp.get("construction_period_months")
    demolition_months = (input.get("maintenance_and_stage_parameters", {}).get("end_of_life_stage_costs", {})
                         .get("demolition_and_disposal", {}).get("duration_in_months"))
    if (None not in (analysis_period, construction_months, demolition_months)
            and construction_months + demolition_months > analysis_period * 12):
        report["errors"].append(
            f"construction period ({construction_months} months) + demolition duration ({demolition_months} months) "
            f"is longer than the analysis period ({analysis_period} years)."
        )

    # A repair cannot start while the previous one is still running: the overlapping one is dropped
    repair = use.get("major", {}).get("repair", {})
    if (repair.get("interval_in_years") is not None
            and repair.get("duration_in_months", 0) > repair["interval_in_years"] * 12):
        report["warnings"].append(
            f"stage_costs -> major -> repair: duration ({repair['duration_in_months']} months) is longer than "
            f"the interval ({repair['interval_in_years']} years), so repairs that start while the previous one is running "
            f"are dropped."
        )

    for name, interval in intervals.items():
        if interval is not None and service_life is not None and interval >= service_life:
            report["warnings"].append(
                f"stage_costs -> {name}: interval ({interval} years) is not shorter than "
                f"service life ({service_life} years), so it never happens and its cost is 0."
            )

    # --------------------------------------------------
    # GLOBAL MODE CHECK
    # --------------------------------------------------

    if is_global:
        # Ensure traffic block is not mistakenly used
        if "traffic_and_road_data" in input:
            report["warnings"].append(
                "Global mode enabled. traffic_and_road_data will be ignored."
            )

        return report

    # --------------------------------------------------
    # NON-GLOBAL MODE VALIDATION
    # --------------------------------------------------

    # Ensure traffic data exists in non-global mode
    if "traffic_and_road_data" not in input:
        report["errors"].append("Non-global mode requires traffic_and_road_data block.")
        return report

    trd = input["traffic_and_road_data"]
    # InputMetaData.from_dict keeps no traffic block when all counts are 0: the same as ADT = 0
    if trd is None:
        return report
    veh_data = trd["vehicle_data"]

    # --------------------------------------------------
    # Early exit: ADT = 0 means user opts out of RUC
    # Skip all transport-related checks
    # --------------------------------------------------
    total_adt = sum(v.get("vehicles_per_day", 0) for v in veh_data.values())
    if total_adt == 0:
        return report
    # Read after the ADT check: with ADT = 0 the road and accident blocks can be left out
    add_in = trd["road_and_detour"]

    # --------------------------------------------------
    # 1. Suggestion Sync – Carriageway Code
    # --------------------------------------------------

    valid_lane_codes = [
        l["code"] for l in suggestions.get("road_geometry", {}).get("lane_types", [])
    ]

    if add_in["alternate_road_lane_type"] not in valid_lane_codes:
        report["errors"].append(
            f"Geometry Error: '{add_in['alternate_road_lane_type']}' "
            f"is not valid. Expected one of {valid_lane_codes}."
        )

    # --------------------------------------------------
    # 1b. Work zone multiplier (crash rate multiplier)
    # A work zone usually increases the crash rate (FHWA-HOP-12-005 gives 1.2 to 1.9).
    # No official document gives an upper limit, so the message does not state one.
    # --------------------------------------------------

    work_zone_multiplier = add_in["work_zone_multiplier"]
    if work_zone_multiplier < 1:
        report["warnings"].append(
            "work_zone_multiplier is less than 1, so the work zone decreases the accident cost."
        )
    if work_zone_multiplier > WORK_ZONE_MULTIPLIER_HIGH:
        report["warnings"].append(
            "work_zone_multiplier is unusually high. Make sure that the value is correct."
        )

    # --------------------------------------------------
    # 2. Capacity Comparison (Informational)
    # --------------------------------------------------

    try:
        std_capacity = CarriagewayStandards.get_capacity(
            add_in["alternate_road_lane_type"]
        )

        if add_in["hourly_capacity"] != std_capacity:
            report["info"].append(
                f"User-provided hourly_capacity ({add_in['hourly_capacity']}) "
                f"differs from standard ({std_capacity})."
            )
    except Exception:
        report["warnings"].append("Unable to fetch standard capacity for carriageway.")

    # ==========================================================
    # 3. Suggestion Sync – Required Vehicles
    # ==========================================================

    required_vehicle_codes = [
        v["code"] for v in suggestions.get("traffic", {}).get("vehicle_options", [])
    ]

    model_vehicle_codes = list(veh_data.keys())

    # Ensure all required suggestion vehicles exist in model
    for code in required_vehicle_codes:
        if code not in model_vehicle_codes:
            report["errors"].append(
                f"Traffic Sync Error: Required vehicle '{code}' missing in input."
            )

    # Ensure no unknown vehicle types appear
    for code in model_vehicle_codes:
        if code not in required_vehicle_codes:
            report["warnings"].append(
                f"Traffic Sync Warning: Unexpected vehicle '{code}' not defined in suggestions."
            )

    # --------------------------------------------------
    # 4. WPI Mapping Integrity (skipped if eval_wpi is False)
    # --------------------------------------------------

    if eval_wpi:
        if wpi is None:
            report["errors"].append(
                "WPI Error: 'wpi' must be provided when 'eval_wpi' is True."
            )
            return report

        wpi_block = wpi.get("WPI", {})

        # Severity mapping — fatal/major/minor are per-vehicle keys and can differ by vehicle;
        # the accident cost weights every row by accident share, so check every row
        for vehicle_key, vehicle_wpi in wpi_block.items():
            for sev in ["fatal", "major", "minor"]:
                if sev not in vehicle_wpi:
                    report["errors"].append(
                        f"WPI Error: Missing medical cost index for severity '{sev}' of vehicle '{vehicle_key}'."
                    )

        # Vehicle mapping — vehicle must exist as a top-level key in WPI block
        for code in veh_data.keys():
            lookup_key = "ordinary_buses" if code == "deluxe_buses" else code
            if lookup_key not in wpi_block:
                report["errors"].append(
                    f"WPI Error: Missing WPI entry for vehicle '{lookup_key}'."
                )

    return report
