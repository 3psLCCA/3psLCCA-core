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
from three_ps_lcca_core.inputs.input import InputMetaData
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

    # --- 2. Normalise input_data to dict and resolve is_global ---
    if isinstance(input_data, dict):
        gp = input_data.get("general_parameters")
        if gp is None:
            raise ValueError("Missing 'general_parameters' block.")
        if not isinstance(gp, dict):
            raise TypeError("'general_parameters' must be a dict.")

        is_global = gp.get("use_global_road_user_calculations")

        if is_global is True:
            InputGlobalMetaData.from_dict(input_data)  # validate structure early
        elif is_global is False:
            InputMetaData.from_dict(input_data)  # validate structure early
        else:
            raise ValueError(
                "'use_global_road_user_calculations' must be True or False."
            )

    elif isinstance(input_data, (InputMetaData, InputGlobalMetaData)):
        is_global = isinstance(input_data, InputGlobalMetaData)
        input_data = input_data.to_dict()

    else:
        raise TypeError(
            "input_data must be a dict, InputMetaData, or InputGlobalMetaData."
        )

    # --- 3. Normalise wpi to dict ---
    if isinstance(wpi, dict):
        WPIMetaData.from_dict(
            wpi
        )  # validate structure early; dict form is retained downstream
    elif isinstance(wpi, WPIMetaData):
        wpi = wpi.to_dict()
    elif wpi is not None:
        raise TypeError("wpi must be a dict or WPIMetaData instance.")
    # wpi=None is valid: when is_global=True, eval_wpi=False so wpi is never inspected;
    # when is_global=False, eval_wpi=True and the validator will raise if wpi is required but absent.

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
    # eval_wpi=False when is_global is True — WPI is not needed and may not be provided
    validation_report = ironclad_validator(
        input_data, suggestions, wpi, eval_wpi=not is_global
    )

    if validation_report["errors"]:
        raise ValueError(
            f"Input validation failed with errors:\n{validation_report['errors']}"
        )

    # Also keep the WPI year warning in the results, not only on the console
    if wpi is not None:
        wpi_year_message = year_warning(wpi.get("year"))
        if wpi_year_message is not None:
            validation_report["warnings"].append(wpi_year_message)

    # --- 5. Calculate or fetch RUC ---
    if is_global:
        # Use provided RUC from input_data
        ruc_results = input_data.get(
            "daily_road_user_cost_with_vehicular_emissions", {}
        )

    else:
        # Calculate RUC normally
        traffic_data = input_data.get("traffic_and_road_data", {})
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
    stage_params = input_data.get("maintenance_and_stage_parameters", {}).copy()
    stage_params["general"] = input_data.get("general_parameters", {})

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
