import os
import warnings

from .road_user_cost.main import calculate_road_user_costs
from .utils.cash_flow import build_cash_flow
from .stage_cost_v2.schedule import resolve_schedule
from .stage_cost_v2.report import report_data as schedule_report
from .stage_cost_v2.costs import stage_costs
from .stage_cost_v2.cost_report import report_data as stage_cost_report
from .utils.report_file import write_json
from .utils.dump_to_file import dump_to_file
from .utils.list_suggestions import get_IRC_standard_suggestions
from .utils.input_validator import ironclad_validator
from three_ps_lcca_core.inputs.input import InputMetaData, get_value
from three_ps_lcca_core.inputs.input_global import InputGlobalMetaData
from three_ps_lcca_core.inputs.wpi import WPIMetaData, year_warning


def run_full_lcc_analysis(input_data, wpi=None, debug=False, report=True, debug_dir="."):
    """
    Entry point for the OSDAG LCC module.
    Validates input, coordinates Road User Cost (RUC) calculations, and
    computes Life Cycle Stage Costs.

    Args:
        input_data (dict | InputMetaData | InputGlobalMetaData): Project input,
            including the construction_costs section (initial cost, initial kgCO2e,
            scrap value).
        wpi (dict | WPIMetaData, optional): Wholesale price index. Required when
            use_global_road_user_calculations is False.
        debug (bool, optional): If True, dumps intermediate inputs to <debug_dir>/debug/ and writes
            every report page to <debug_dir>/report/<name>.json. Implies report=True.
        report (bool, optional): If True, results["report"] holds every report page by name:
            the road user cost pages (voc_calc_report, accident_calc_report, vot_calc_report,
            carbon_calc_report; only when RUC is calculated), schedule_report and stage_cost_report.
        debug_dir (str | os.PathLike, optional): Folder for the debug/ and report/ folders when
            debug is True. Default: the current folder.

    Returns:
        dict: Stage-wise LCC results (initial, use, reconstruction, end-of-life),
            plus "report" when report is True.

    Raises:
        TypeError: If input_data or wpi are of unexpected types.
        ValueError: If input fails validation or required fields are missing.
    """

    if not isinstance(debug_dir, (str, os.PathLike)):
        raise TypeError(f"debug_dir must be a folder path (str or os.PathLike), got {debug_dir!r}")
    debug_folder = os.path.join(debug_dir, "debug")
    report_folder = os.path.join(debug_dir, "report")
    report = report or debug
    reports = {} if report else None  # report pages by name, filled by each calculation

    # --- 1. Load standard suggestions for validation ---
    suggestions = get_IRC_standard_suggestions()

    # --- 2. Check the input once, then work only on the checked copy as a dict ---
    if isinstance(input_data, dict):
        flag = "general_parameters.use_global_road_user_calculations"
        is_global = get_value(input_data, flag)
        if not isinstance(is_global, bool):
            raise TypeError(f"'{flag}' must be True or False, got {is_global!r}")
        input_class = InputGlobalMetaData if is_global else InputMetaData
        # The checked copy has no traffic block in global mode, so warn here that it is ignored
        ignored_traffic_block = is_global and "traffic_and_road_data" in input_data
        input_data = input_class.from_dict(input_data)
    elif isinstance(input_data, (InputMetaData, InputGlobalMetaData)):
        ignored_traffic_block = False
    else:
        raise TypeError(
            "input_data must be a dict, InputMetaData, or InputGlobalMetaData."
        )
    is_global = isinstance(input_data, InputGlobalMetaData)
    input_data = input_data.to_dict()

    # --- 3. Check wpi once, then use the checked copy as a dict ---
    # Only detailed mode with traffic uses wpi: a wpi that is not used is ignored, not checked
    uses_wpi = input_data.get("traffic_and_road_data") is not None
    if not uses_wpi:
        wpi = None
    if isinstance(wpi, dict):
        wpi = WPIMetaData.from_dict(wpi)
    if isinstance(wpi, WPIMetaData):
        wpi = wpi.to_dict()
    elif wpi is not None:
        raise TypeError("wpi must be a dict or WPIMetaData instance.")
    # wpi=None is an error only when wpi is used: the validator reports it

    # --- 3b. Dump all normalised inputs for debugging ---
    if debug:
        dump_to_file(
            "A0_Core_Inputs.json",
            {
                "is_global": is_global,
                "input_data": input_data,
                "wpi": wpi,
            },
            debug_folder,
        )

    # --- 4. Validate Input ---
    validation_report = ironclad_validator(input_data, suggestions, wpi)

    if validation_report["errors"]:
        raise ValueError("Input validation failed:\n" + "\n".join(validation_report["errors"]))
    if ignored_traffic_block:
        validation_report["warnings"].append("Global mode enabled. traffic_and_road_data will be ignored.")

    # Also keep the WPI year warning in the results, not only on the console
    if wpi is not None:
        wpi_year_message = year_warning(wpi.get("year"))
        if wpi_year_message is not None:
            validation_report["warnings"].append(wpi_year_message)

    # --- 5. Calculate or fetch RUC ---
    if is_global:
        # Use provided RUC from input_data
        ruc_results = input_data["daily_road_user_cost_with_vehicular_emissions"]

    else:
        # Calculate RUC normally
        traffic_data = input_data["traffic_and_road_data"]
        # Keep the calculation warnings (e.g. a fuel equation set to 0) in the results, not only on the console
        with warnings.catch_warnings(record=True) as calculation_warnings:
            warnings.simplefilter("always")
            ruc_results = calculate_road_user_costs(traffic_data, wpi, reports)
        for calculation_warning in calculation_warnings:
            message = str(calculation_warning.message)
            if message not in validation_report["warnings"]:
                validation_report["warnings"].append(message)
            warnings.warn(message, calculation_warning.category, stacklevel=2)

    # --- 6. Prepare Stage Cost Parameters ---
    stage_params = dict(input_data["maintenance_and_stage_parameters"])
    stage_params["general"] = input_data["general_parameters"]

    # Construction costs plus RUC results (a copy: input_data is not changed)
    construction_costs = dict(input_data["construction_costs"])
    construction_costs["daily_road_user_cost_with_vehicular_emissions"] = ruc_results

    if debug:
        dump_to_file(
            "Stage_Cost_Calculator_Inputs.json",
            {"stage_params": stage_params, "construction_costs": construction_costs},
            debug_folder,
        )
        dump_to_file("A0_Validation_report.json", validation_report, debug_folder)

    # --- 7. Stage costs: conflict-free schedule (SPWF per activity), then each activity priced ---
    schedule_tables = {} if report else None
    resolved = resolve_schedule(stage_params, schedule_tables)
    cost_tables = {} if report else None
    results = stage_costs(stage_params, construction_costs, resolved, cost_tables)
    results["warnings"] = validation_report["warnings"]
    results["notes"] = validation_report["info"]
    # year from base (year 0) -> {pwf, inflation_factor, components: {item: cost per event at base-year prices}}
    results["cash_flow"] = build_cash_flow(stage_params, results, resolved)

    if report:
        reports["schedule_report"] = schedule_report(schedule_tables)
        reports["stage_cost_report"] = stage_cost_report(cost_tables)
        results["report"] = reports
    if debug:
        for name, page in reports.items():
            write_json(page, os.path.join(report_folder, name + ".json"))
    return results
