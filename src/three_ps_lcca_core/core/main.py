"""Entry point of the engine: check the input, get the daily road user cost (RUC),
then work out the stage costs and the cash flow.

Steps:
    1. Check the input. The flag general_parameters.use_global_road_user_calculations picks the mode:
       detailed (traffic data) or global (daily RUC given directly).
    2. Get the daily RUC: worked out from the traffic data and WPI, or taken from the global input.
    3. Stage costs from the clean input and the RUC, plus the cash flow when asked.
"""
import warnings

from .road_user_cost.main import calculate_road_user_costs
from .road_user_cost.vehicle_operation_cost.utils.vocOutputBuilder import SpeedError
from .stage_cost.costs import calculate_stage_costs
from three_ps_lcca_core.inputs.input import DAILY_RUC, validate_input


def run_full_lcc_analysis(input_data, wpi=None, cash_flow=False, detect_clashes=False):
    """Run the whole analysis.

    Args:
        input_data (dict): detailed or global input (see examples/).
        wpi (dict, optional): wholesale price index. Needed only in detailed mode with traffic.
        cash_flow (bool, optional): also return the cash flow by year. Default False.
        detect_clashes (bool, optional): drop events that clash with another activity. Default False.

    Returns a dict:
        success:  True when the analysis ran.
        errors:   every problem found in the input or the WPI, one line each (empty on success).
                  A case the checks missed comes as "internal error (...): ...".
        result:   the stage costs by stage, plus "cash_flow" when cash_flow is True; None when
                  success is False.
        warnings: values to check that did not stop the run, one line each.
    """
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            errors, result = analyse(input_data, wpi, cash_flow, detect_clashes)
        except Exception as error:
            # The checks should stop every bad input first, so this is a case they missed:
            # still give it back in the list, so the calling app never crashes
            errors, result = [f"internal error ({type(error).__name__}): {error}"], None
    # The same warning can come once per vehicle or per year: list it once
    messages = list(dict.fromkeys(str(warning.message) for warning in caught))
    return {"success": not errors, "errors": errors, "result": result, "warnings": messages}


def analyse(input_data, wpi, cash_flow, detect_clashes):
    """The steps of the analysis. Returns (errors, result); result is None when there are errors."""
    checked = validate_input(input_data, wpi)
    if not checked["success"]:
        return checked["errors"], None
    inputs = checked["inputs"]
    if inputs["general_parameters"]["use_global_road_user_calculations"]:
        ruc = inputs[DAILY_RUC]
    else:
        try:
            ruc = calculate_road_user_costs(inputs["traffic_and_road_data"], inputs["wpi"])
        except SpeedError as error:
            # The IRC speed equations fall to 0 on very rough or hilly roads
            return [f"traffic_and_road_data.road_and_detour: {error}. Check road_roughness_mm_per_km, "
                    f"road_rise_m_per_km and road_fall_m_per_km."], None

    return [], calculate_stage_costs(inputs, ruc, detect_clashes, cash_flow)
